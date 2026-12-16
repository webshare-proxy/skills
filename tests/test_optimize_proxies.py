"""Tests for proxy-optimizer's analysis and replacement plan.

Run with: python3 -m unittest discover -s tests
"""

import importlib.util
import pathlib
import unittest

SCRIPT = (pathlib.Path(__file__).resolve().parents[1]
          / "skills" / "proxy-optimizer" / "scripts" / "optimize_proxies.py")
_spec = importlib.util.spec_from_file_location("optimize_proxies", SCRIPT)
op = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(op)


def result(ip, country, asn, ok):
    return {
        "proxy_address": ip, "port": 8000, "country_code": country,
        "city_name": "", "asn_name": f"Net {asn}", "asn_number": asn,
        "success": ok, "status_code": 200 if ok else 403,
        "latency_ms": 100, "error": None if ok else "HTTP 403: Forbidden",
    }


# ZA: AS100 is blocked outright, AS101 passes.
# US: one failure on AS200 (which also passes elsewhere); AS300 passes but is
# seen in both US and DE, so it can't be trusted to keep proxies in the US.
RESULTS = [
    result("10.0.1.1", "ZA", 100, False),
    result("10.0.2.1", "ZA", 100, False),
    result("10.1.0.1", "ZA", 101, True),
    result("10.1.0.2", "ZA", 101, True),
    result("20.0.0.1", "US", 200, False),
    result("20.0.0.2", "US", 200, True),
    result("30.0.0.1", "US", 300, True),
    result("30.0.0.2", "DE", 300, True),
]


def recommend(results, credits):
    analysis = op.analyze_results(results)
    plan = {"id": 7, "proxy_replacements_available": credits}
    return op.build_recommendations(analysis, results, plan)


class ReplacementPlanTest(unittest.TestCase):
    def actions_by_country(self, recs):
        return {a["country_code"]: a for a in recs["mcp_actions"]}

    def test_one_call_per_country_in_the_tools_argument_shape(self):
        actions = self.actions_by_country(recommend(RESULTS, credits=10))
        self.assertEqual(set(actions), {"ZA", "US"})
        self.assertEqual(actions["ZA"]["params"], {
            "plan_id": 7, "to_replace": "10.0.1.1,10.0.2.1",
            "replace_with": "AS101", "dry_run": True,
        })
        self.assertEqual(actions["US"]["params"]["to_replace"], "20.0.0.1")

    def test_candidates_skip_failing_and_cross_country_asns(self):
        actions = self.actions_by_country(recommend(RESULTS, credits=10))
        self.assertEqual(actions["ZA"]["replace_with_candidates"], ["AS101", "ZA"])
        self.assertEqual(actions["US"]["replace_with_candidates"], ["US"])

    def test_credits_go_to_the_blocked_asn_first(self):
        recs = recommend(RESULTS, credits=2)
        self.assertFalse(recs["can_replace_all"])
        self.assertEqual(recs["total_ips_to_replace"], 3)
        self.assertEqual(recs["ips_within_credits"], 2)
        self.assertEqual([a["params"]["to_replace"] for a in recs["mcp_actions"]],
                         ["10.0.1.1,10.0.2.1"])

    def test_no_credits_means_no_calls(self):
        recs = recommend(RESULTS, credits=0)
        self.assertEqual(recs["mcp_actions"], [])
        self.assertEqual(recs["total_ips_to_replace"], 3)

    def test_nothing_to_replace_when_everything_passes(self):
        passing = [r for r in RESULTS if r["success"]]
        self.assertEqual(recommend(passing, credits=10), {})


if __name__ == "__main__":
    unittest.main()
