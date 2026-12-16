---
name: proxy-optimizer
version: "2.2"
description: >
  Optimize your Webshare proxy pool for a specific target website. Tests all
  proxies against the target, identifies blocked IPs by country/ASN/subnet
  using data from the webshare CLI, and replaces them via the Webshare MCP.
  Use when proxies are failing on a site, when setting up a new scraping
  target, or when you want to tune your proxy pool. Invoke with a target URL
  as argument.
license: MIT
allowed-tools: Read, Write, Bash(webshare whoami *), Bash(webshare plans *), Bash(webshare proxies list *), Bash(python scripts/optimize_proxies.py *), Bash(python3 scripts/optimize_proxies.py *)
argument-hint: "[target-url]"
metadata:
  category: proxy-management
  long-description: >
    A target-site tuner for your Webshare proxy pool. It probes every proxy
    in a plan against the site you care about, maps the failures to
    countries, ASNs and /24 subnets to expose patterns ("this ASN is 100%
    blocked here"), and then walks you through replacing exactly the blocked
    IPs with ones from networks that passed: dry-run first, explicit
    confirmation, and a re-test to prove the fix. Plan and proxy data come
    from the webshare CLI; the targeted replacement itself runs through the
    Webshare MCP, since per-IP replacement is not in the CLI yet.
  tags: [proxies, blocking, replacement, asn, scraping-targets]
  install: npx skills add webshare-proxy/skills --skill proxy-optimizer
  example-prompts:
    - "My proxies keep failing on example.com — figure out which ones and fix it"
    - "Optimize my proxy pool for https://www.example.com"
    - "Which of my proxies are blocked on this site, grouped by ASN?"
  related: [proxy-manager, scraper]
---

# Target Site Proxy Optimizer

Optimize a Webshare proxy pool for a specific target website by testing,
analyzing, and replacing blocked proxies.

## Invocation

```
/proxy-optimizer https://www.example.com
```

The argument is the target URL to optimize proxies for.

## What this skill does / needs / will not do

**Does:** probes every proxy against the target, ranks failures by
country/ASN/subnet, and drives a confirmed, dry-run-first replacement of the
blocked IPs.

**Needs:**

1. For testing, either:
   - **The `webshare` CLI and Python 3.10+** (the full test). Install the CLI
     with `brew install webshare-proxy/tap/webshare`, sign in with
     `webshare login` (or export `WEBSHARE_API_KEY`), and check with
     `webshare whoami`.
   - **Only the Webshare MCP**, when there is no CLI or shell (for example
     in the Claude apps). Its `test_proxies` tool tests up to 25 proxies an
     hour against a target URL, so this is a sample, not the whole pool.
2. For the replacement step: the Webshare MCP and an active paid plan with
   replacement credits. Installed as a plugin, this skill brings the MCP
   with it; otherwise connect it with
   `claude mcp add --transport http webshare https://mcp.webshare.io/` and
   sign in through `/mcp`. Per-IP replacement is not in the CLI yet, so the
   MCP's `create_proxy_replacement` does this step.

**Will not do:**

- Replace proxies without a dry run and your explicit confirmation.
- Whole-pool refreshes — that is `webshare proxies refresh` territory
  (see the `proxy-manager` skill) and consumes an on-demand refresh.
- Test residential rotating pools per-IP (they have no fixed per-proxy
  address).

## Workflow

### Step 1: Pick the plan and the sample size

```bash
webshare plans list --json
```

If more than one plan is active, show them (id, type, proxy count) and ask
which one to optimize. Pass that id as `--plan-id` in Step 2; the script
refuses to guess when there are several.

If the plan has more than 50 proxies, ask the user:

**"Your plan has N proxies. Test all of them or a sample?"**

Options:
- All N proxies (takes longer)
- Sample of 20 (quick check)
- Sample of 50

If 50 or fewer, skip this question and test all.

### Step 2: Run the optimizer script

Run the script from this skill's directory:

```bash
python3 scripts/optimize_proxies.py --target <TARGET_URL> --plan-id <PLAN_ID> --workers 10 --timeout 15
```

If the user chose a sample, add `--sample N`. The script pulls the plan and
its full proxy list via the `webshare` CLI, prints progress to stderr and
structured JSON to stdout. Parse the JSON output.

**Without the CLI**, test through the MCP instead: call `test_proxies` with
the `plan_id`, the `target_url`, and either `count` or a
`proxy_address__in` list (at most 25 proxies an hour with a target URL).
If it comes back `pending`, follow its `test_id` with `get_proxy_test`
rather than calling `test_proxies` again. Get each tested proxy's country
and ASN from `list_proxies` (`proxy_address__in`), then group the failures
by country, ASN and /24 subnet yourself, the way the script would. Tell the
user the result covers only the proxies tested.

### Step 3: Report findings

Present the results to the user:

```
Proxy Optimization Report for <TARGET_URL>

Success rate: X% (N/M proxies working)

Problem areas:
- Countries: <list countries with failure rates>
- ASNs: <list ASNs with failure rates>
- Subnets: <list /24 subnets with failure rates>

Failed proxies: <count>
Replacement credits available: <count>
```

If success rate is 100%, report that all proxies are working and no action is
needed. Stop here.

### Step 4: Ask if the user wants details

Ask the user: **"Want to see which proxies are failing before we replace
them?"**

If yes, show a table of every failing proxy with its IP, country, ASN, error,
and latency from the `raw_results` in the JSON output. For example:

```
| IP              | Country | ASN                  | Error           | Latency |
|-----------------|---------|----------------------|-----------------|---------|
| 82.27.245.138   | ZA      | Xneelo               | 502 Bad Gateway | 396ms   |
| 82.27.246.135   | ZA      | Xneelo               | 502 Bad Gateway | 413ms   |
| 104.143.224.192 | GB      | Getechbrothers, Mb   | HTTP 429        | 808ms   |
```

Then ask: **"Replace these proxies? (dry run first)"**

If the user says no or wants to skip some, respect that. Only proceed with
the IPs they confirm, and drop the others from `to_replace`.

### Step 5: Dry-run replacement

If there are failures AND the plan has replacement credits, dry-run each
entry in the script's `recommendations.mcp_actions`. The script has already
capped the list at the available credits, worst-blocked networks first, and
split it into one call per country, because the tool takes one destination
per call.

Call `create_proxy_replacement` with each action's `params` as they are:

- `plan_id`: the plan being optimized. Credits come off this plan.
- `to_replace`: the failing IPs, comma-separated (`"1.2.3.4,5.6.7.8"`)
- `replace_with`: one value, the first of `replace_with_candidates`
- `dry_run`: `true`

`replace_with_candidates` lists, in order, ASNs whose proxies all passed in
that country (`"AS7922"`), then the country itself (`"US"`). If a dry run
fails, or returns fewer `proxies_added` than `proxies_removed`, retry the
dry run with the next candidate. If none fills it, `"any"` will, but it can
move proxies to other countries: ask the user before using it.

Present the dry-run results:

```
Dry-run preview:
- ZA: replace 2 proxies with AS64500 (2 available)
- GB: replace 1 proxy with GB (1 available)

Proceed with replacement? (This will use 3 replacement credits)
```

### Step 6: Execute replacement (requires user confirmation)

**CRITICAL: Always ask the user for explicit confirmation before executing.**

If the user confirms, call `create_proxy_replacement` again for each action,
with the `replace_with` value whose dry run passed and `dry_run: false`.

The call waits up to 30 seconds. If the returned `state` is still
`validating` or `pending`, follow the returned `id` with
`get_proxy_replacement` (pass the same `plan_id`) until it is `completed` or
`failed`. Never repeat `create_proxy_replacement` to check on it: that
submits a second replacement.

### Step 7: Verify

Re-run the optimizer script against the same target to confirm the
replacement improved the success rate.

Report the before/after comparison:

```
Before: X% success rate (N failures)
After:  Y% success rate (M failures)
```

## Important Rules

1. **Never skip the dry run.** Always preview before executing.
2. **Never replace without user confirmation.** Replacements consume credits
   and are irreversible.
3. **If replacement credits are 0**, report the findings but explain that
   replacements require credits (available on paid plans).
4. **If all proxies pass**, say so and stop. Don't suggest unnecessary
   replacements.
5. **Stay within the credits.** When more proxies failed than the plan has
   credits for, the script keeps the worst-blocked ASNs and subnets and
   reports `total_ips_to_replace` against `ips_within_credits`. Tell the
   user how many were left out.

## Troubleshooting

- **`webshare` CLI not found**: `brew install webshare-proxy/tap/webshare`
  or download from https://github.com/webshare-proxy/webshare-cli/releases
- **Not signed in**: run `webshare login` (opens the browser), or export
  `WEBSHARE_API_KEY` with a key from https://dashboard.webshare.io/userapi/keys
- **"several active plans"**: rerun the script with `--plan-id`
- **No active plan found**: User needs an active Webshare subscription
- **0 replacement credits**: Available on paid plans only; user may need to
  upgrade
- **All proxies timeout**: Target site may be completely blocking datacenter
  IPs; suggest trying residential proxies instead
- **Replacement step fails**: Check the Webshare MCP is connected
  (`claude mcp list`); the CLI alone cannot execute targeted replacements
