#!/usr/bin/env python3
"""
Target Site Proxy Optimizer

Tests all proxies in a Webshare plan against a target URL, identifies which
proxies/countries/ASNs are blocked, and outputs a structured report that an
AI agent can use to drive replacements via the Webshare MCP.

Plan and proxy data come from the webshare CLI (signed in with
`webshare login`, or WEBSHARE_API_KEY); only the target-site probes talk to
the network directly. Runs on Python 3.10+.

Usage:
    python optimize_proxies.py --target https://example.com
    python optimize_proxies.py --target https://example.com --plan-id 12345
    python optimize_proxies.py --target https://example.com --timeout 10 --workers 20
"""

import argparse
import json
import random
import shutil
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed


def cli_json(*args):
    """Run a webshare CLI command with --json and return the parsed output."""
    cli = shutil.which("webshare")
    if not cli:
        print("ERROR: webshare CLI not found on PATH. Install it with "
              "`brew install webshare-proxy/tap/webshare` or from "
              "https://github.com/webshare-proxy/webshare-cli/releases",
              file=sys.stderr)
        sys.exit(1)
    result = subprocess.run([cli, *args, "--json"],
                            capture_output=True, text=True, timeout=300)
    if result.returncode != 0:
        print(f"ERROR: webshare {' '.join(args)} failed: "
              f"{result.stderr.strip()}", file=sys.stderr)
        sys.exit(1)
    return json.loads(result.stdout)


def fetch_all_proxies(plan_id):
    # `proxies list` stops at 100 proxies unless --limit 0 asks for all.
    proxies = cli_json("proxies", "list", "--plan", str(plan_id),
                       "--mode", "direct", "--limit", "0")
    # Residential pools have no per-proxy address; those can't be probed.
    return [p for p in proxies if p.get("proxy_address")]


def pick_plan(plan_id):
    """Return the plan to test: the one asked for, or the only active one."""
    if plan_id:
        return cli_json("plans", "show", str(plan_id))
    plans = cli_json("plans", "list")
    active = [p for p in plans if p.get("status") == "active"]
    if len(active) == 1:
        return active[0]
    if not active:
        print("ERROR: No active plan found", file=sys.stderr)
        sys.exit(1)
    print("ERROR: the account has several active plans; pass --plan-id with "
          "one of:", file=sys.stderr)
    for p in active:
        print(f"  {p['id']}: {p.get('proxy_type', '?')}/"
              f"{p.get('proxy_subtype', '?')}, "
              f"{p.get('proxy_count', '?')} proxies", file=sys.stderr)
    sys.exit(2)


def test_proxy(proxy, target_url, timeout):
    ip = proxy["proxy_address"]
    port = proxy["port"]
    user = proxy["username"]
    pw = proxy["password"]

    proxy_url = f"http://{user}:{pw}@{ip}:{port}"

    handler = urllib.request.ProxyHandler({
        "http": proxy_url,
        "https": proxy_url,
    })
    ctx = ssl.create_default_context()
    https_handler = urllib.request.HTTPSHandler(context=ctx)
    opener = urllib.request.build_opener(handler, https_handler)

    base = {
        "proxy_address": ip,
        "port": port,
        "country_code": proxy["country_code"],
        "city_name": proxy.get("city_name", ""),
        "asn_name": proxy.get("asn_name", ""),
        "asn_number": proxy.get("asn_number"),
    }
    start = time.time()
    try:
        req = urllib.request.Request(target_url)
        req.add_header("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
        resp = opener.open(req, timeout=timeout)
        status = resp.getcode()
        return {**base, "success": 200 <= status < 400, "status_code": status,
                "latency_ms": round((time.time() - start) * 1000), "error": None}
    except urllib.error.HTTPError as e:
        return {**base, "success": False, "status_code": e.code,
                "latency_ms": round((time.time() - start) * 1000),
                "error": f"HTTP {e.code}: {e.reason}"}
    except Exception as e:
        return {**base, "success": False, "status_code": None,
                "latency_ms": round((time.time() - start) * 1000),
                "error": str(e)}


def analyze_results(results):
    by_country = defaultdict(lambda: {"total": 0, "failed": 0, "ips": []})
    by_asn = defaultdict(lambda: {"total": 0, "failed": 0, "name": "", "ips": []})
    by_subnet = defaultdict(lambda: {"total": 0, "failed": 0, "ips": []})
    failed_ips = []

    for r in results:
        ip = r["proxy_address"]
        cc = r["country_code"]
        asn = r["asn_number"]
        subnet = ".".join(ip.split(".")[:3]) + ".0/24"

        by_country[cc]["total"] += 1
        by_asn[asn]["total"] += 1
        by_asn[asn]["name"] = r["asn_name"]
        by_subnet[subnet]["total"] += 1

        if not r["success"]:
            for group in (by_country[cc], by_asn[asn], by_subnet[subnet]):
                group["failed"] += 1
                group["ips"].append(ip)
            failed_ips.append(ip)

    def problems(groups, key=str):
        found = {
            key(k): {
                **({"name": d["name"]} if "name" in d else {}),
                "total": d["total"],
                "failed": d["failed"],
                "failure_rate": round(d["failed"] / d["total"] * 100, 1),
                "failed_ips": d["ips"],
            }
            for k, d in groups.items()
            if d["failed"] > 0
        }
        return dict(sorted(found.items(), key=lambda x: x[1]["failure_rate"], reverse=True))

    total = len(results)
    failed = len(failed_ips)
    return {
        "total_proxies": total,
        "failed_proxies": failed,
        "success_rate": round((total - failed) / total * 100, 1) if total else 0,
        "failed_ips": failed_ips,
        "problem_countries": problems(by_country),
        "problem_asns": problems(by_asn),
        "problem_subnets": problems(by_subnet),
    }


def clean_asns_by_country(results):
    """Map country -> ASNs that passed every test there, most-tested first.

    An ASN is only offered for a country when every tested proxy on it sits
    in that country, so replacing with it shouldn't move proxies abroad.
    """
    stats = defaultdict(lambda: {"total": 0, "failed": 0})
    countries = defaultdict(set)
    for r in results:
        if r["asn_number"] is None:
            continue
        countries[r["asn_number"]].add(r["country_code"])
        s = stats[r["asn_number"]]
        s["total"] += 1
        if not r["success"]:
            s["failed"] += 1

    clean = defaultdict(list)
    for asn, s in sorted(stats.items(), key=lambda kv: -kv[1]["total"]):
        if s["failed"] == 0 and len(countries[asn]) == 1:
            clean[next(iter(countries[asn]))].append(asn)
    return clean


def build_recommendations(analysis, results, plan):
    if analysis["failed_proxies"] == 0:
        return {}

    recs = []
    for asn_id, data in analysis["problem_asns"].items():
        if data["failure_rate"] == 100 and data["total"] >= 2:
            recs.append({
                "action": "replace_by_asn",
                "reason": f"ASN {data['name']} (AS{asn_id}) has 100% failure rate ({data['total']} proxies)",
                "ips_to_replace": data["failed_ips"],
                "count": len(data["failed_ips"]),
            })

    for subnet, data in analysis["problem_subnets"].items():
        if data["failure_rate"] == 100 and data["total"] >= 2:
            already_covered = any(
                set(data["failed_ips"]).issubset(set(r["ips_to_replace"]))
                for r in recs
            )
            if not already_covered:
                recs.append({
                    "action": "replace_by_subnet",
                    "reason": f"Subnet {subnet} has 100% failure rate ({data['total']} proxies)",
                    "ips_to_replace": data["failed_ips"],
                    "count": len(data["failed_ips"]),
                })

    covered_ips = set()
    for r in recs:
        covered_ips.update(r["ips_to_replace"])

    remaining = [ip for ip in analysis["failed_ips"] if ip not in covered_ips]
    if remaining:
        recs.append({
            "action": "replace_individual",
            "reason": f"{len(remaining)} additional proxy(ies) failed individually",
            "ips_to_replace": remaining,
            "count": len(remaining),
        })

    # Worst first: whole blocked ASNs, then blocked subnets, then the rest.
    # Credits cap how many get replaced, so the order decides what's left out.
    ordered = list(dict.fromkeys(ip for r in recs for ip in r["ips_to_replace"]))
    credits = plan.get("proxy_replacements_available") or 0
    selected = ordered[:credits]

    return {
        "recommendations": recs,
        "total_ips_to_replace": len(ordered),
        "replacement_credits_available": credits,
        "can_replace_all": len(ordered) <= credits,
        "ips_within_credits": len(selected),
        "mcp_actions": build_mcp_actions(plan["id"], selected, results),
    }


def build_mcp_actions(plan_id, ips, results):
    """One create_proxy_replacement call per country, as the tool takes one
    destination per call. Each starts as a dry run with the first candidate;
    the rest are fallbacks if the dry run can't fill the replacement."""
    if not ips:
        return []
    by_ip = {r["proxy_address"]: r for r in results}
    clean = clean_asns_by_country(results)
    by_country = defaultdict(list)
    for ip in ips:
        by_country[by_ip[ip]["country_code"]].append(ip)

    actions = []
    for cc, cc_ips in by_country.items():
        candidates = [f"AS{asn}" for asn in clean.get(cc, [])[:2]] + [cc]
        actions.append({
            "tool": "create_proxy_replacement",
            "description": f"Replace {len(cc_ips)} failing {cc} proxies",
            "country_code": cc,
            "params": {
                "plan_id": plan_id,
                "to_replace": ",".join(cc_ips),
                "replace_with": candidates[0],
                "dry_run": True,
            },
            "replace_with_candidates": candidates,
        })
    return actions


def main():
    parser = argparse.ArgumentParser(description="Test proxies against a target site and find what to replace")
    parser.add_argument("--target", required=True, help="Target URL to test proxies against")
    parser.add_argument("--plan-id", type=int, help="Webshare plan ID (required when the account has several active plans)")
    parser.add_argument("--timeout", type=int, default=15, help="Request timeout in seconds (default: 15)")
    parser.add_argument("--workers", type=int, default=10, help="Concurrent test workers (default: 10)")
    parser.add_argument("--sample", type=int, help="Test only N random proxies instead of all")
    args = parser.parse_args()

    print(f"Target: {args.target}", file=sys.stderr)

    plan = pick_plan(args.plan_id)
    plan_id = plan["id"]
    print(f"Plan: {plan_id} ({plan.get('proxy_type', '?')}/{plan.get('proxy_subtype', '?')}, {plan.get('proxy_count', '?')} proxies, {plan.get('proxy_replacements_available', 0)} replacement credits)", file=sys.stderr)

    print("Fetching proxy list...", file=sys.stderr)
    proxies = fetch_all_proxies(plan_id)
    print(f"Found {len(proxies)} proxies", file=sys.stderr)

    if args.sample and args.sample < len(proxies):
        proxies = random.sample(proxies, args.sample)
        print(f"Sampling {args.sample} proxies", file=sys.stderr)

    print(f"Testing {len(proxies)} proxies against {args.target} ({args.workers} workers, {args.timeout}s timeout)...", file=sys.stderr)

    results = []
    done = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(test_proxy, p, args.target, args.timeout): p for p in proxies}
        for future in as_completed(futures):
            result = future.result()
            results.append(result)
            done += 1
            status = "OK" if result["success"] else "FAIL"
            print(f"  [{done}/{len(proxies)}] {result['proxy_address']} ({result['country_code']}) -> {status} {result.get('error') or result.get('status_code', '')} ({result['latency_ms']}ms)", file=sys.stderr)

    analysis = analyze_results(results)
    recommendations = build_recommendations(analysis, results, plan)

    output = {
        "target": args.target,
        "plan_id": plan_id,
        "plan_product": f"{plan.get('proxy_type', '?')}/{plan.get('proxy_subtype', '?')}",
        "summary": {
            "total_tested": analysis["total_proxies"],
            "successful": analysis["total_proxies"] - analysis["failed_proxies"],
            "failed": analysis["failed_proxies"],
            "success_rate": analysis["success_rate"],
        },
        "problem_countries": analysis["problem_countries"],
        "problem_asns": analysis["problem_asns"],
        "problem_subnets": analysis["problem_subnets"],
        "recommendations": recommendations,
        "raw_results": results,
    }

    print(json.dumps(output, indent=2))

    print("\n--- Summary ---", file=sys.stderr)
    print(f"Success rate: {analysis['success_rate']}% ({analysis['total_proxies'] - analysis['failed_proxies']}/{analysis['total_proxies']})", file=sys.stderr)
    if analysis["failed_proxies"] > 0:
        print(f"Failed proxies: {analysis['failed_proxies']}", file=sys.stderr)
        if analysis["problem_countries"]:
            countries = ", ".join(f"{cc} ({d['failure_rate']}%)" for cc, d in analysis["problem_countries"].items())
            print(f"Problem countries: {countries}", file=sys.stderr)
        if analysis["problem_asns"]:
            asns = ", ".join(f"{d['name']} ({d['failure_rate']}%)" for d in analysis["problem_asns"].values())
            print(f"Problem ASNs: {asns}", file=sys.stderr)
        if recommendations.get("mcp_actions"):
            print(f"\nRecommended MCP action: replace {recommendations['ips_within_credits']} of {recommendations['total_ips_to_replace']} failing proxies ({recommendations['replacement_credits_available']} credits available)", file=sys.stderr)
        elif recommendations:
            print("\nNo replacement credits left on this plan.", file=sys.stderr)
    else:
        print("All proxies working — no action needed.", file=sys.stderr)


if __name__ == "__main__":
    main()
