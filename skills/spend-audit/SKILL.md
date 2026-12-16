---
name: spend-audit
version: "2.1"
description: >
  Audits a Webshare account for wasted proxy spend and recommends plan
  adjustments based on the account's own historical usage, using the webshare
  CLI or the Webshare MCP. Use periodically (e.g. monthly) or whenever asked to review proxy
  costs, find savings, cut spend, or right-size plans. Strictly read-only —
  it recommends, it never changes the account.
license: MIT
allowed-tools: Read, Write, Bash(webshare whoami*), Bash(webshare account*), Bash(webshare plans *), Bash(webshare stats*), Bash(webshare activity list*), Bash(webshare activity export*), Bash(webshare transactions *), Bash(webshare config show*), Bash(webshare ipauth list*), Bash(webshare subusers list*), Bash(webshare proxies replaced*), Bash(webshare notifications list*)
# Claude Code blocks these while the skill runs. The MCP server appears under
# a different name depending on how it was connected: bundled with this
# plugin, as a claude.ai connector, or added by hand as "webshare".
disallowed-tools:
  - Bash(webshare proxies refresh *)
  - Bash(webshare config set *)
  - Bash(webshare ipauth add *)
  - Bash(webshare ipauth remove *)
  - Bash(webshare subusers create *)
  - Bash(webshare subusers update *)
  - Bash(webshare subusers delete *)
  - Bash(webshare notifications dismiss *)
  - Bash(webshare logout *)
  - mcp__plugin_webshare_webshare__allocate_unallocated_countries
  - mcp__plugin_webshare_webshare__cancel_auto_renewal
  - mcp__plugin_webshare_webshare__create_ip_authorization
  - mcp__plugin_webshare_webshare__create_proxy_replacement
  - mcp__plugin_webshare_webshare__delete_ip_authorization
  - mcp__plugin_webshare_webshare__refresh_proxy_list
  - mcp__plugin_webshare_webshare__remove_payment_method
  - mcp__claude_ai_Webshare__allocate_unallocated_countries
  - mcp__claude_ai_Webshare__cancel_auto_renewal
  - mcp__claude_ai_Webshare__create_ip_authorization
  - mcp__claude_ai_Webshare__create_proxy_replacement
  - mcp__claude_ai_Webshare__delete_ip_authorization
  - mcp__claude_ai_Webshare__refresh_proxy_list
  - mcp__claude_ai_Webshare__remove_payment_method
  - mcp__webshare__allocate_unallocated_countries
  - mcp__webshare__cancel_auto_renewal
  - mcp__webshare__create_ip_authorization
  - mcp__webshare__create_proxy_replacement
  - mcp__webshare__delete_ip_authorization
  - mcp__webshare__refresh_proxy_list
  - mcp__webshare__remove_payment_method
metadata:
  category: cost-optimization
  long-description: >
    A proxy-spend auditor that compares what a Webshare account pays for
    against what it actually uses. It pulls every plan, its real prices, the
    payment history and the usage record through the webshare CLI or the
    Webshare MCP, then flags over-allocated countries, idle plans, oversized
    bandwidth and proxy counts, and monthly plans that would be cheaper
    yearly. Every finding carries real numbers traceable to real data, and
    right-sizing proposals are priced with a live quote when the MCP is
    connected. The audit is strictly read-only: it only pre-approves
    read-only commands, and in Claude Code every command and MCP tool that
    could change the account is blocked while it runs.
  tags: [cost, savings, audit, plans, billing, read-only]
  install: npx skills add webshare-proxy/skills --skill spend-audit
  example-prompts:
    - "Audit my Webshare spend and tell me where I'm wasting money"
    - "Are any of my proxy plans oversized for what I actually use?"
    - "Would switching my Webshare plans to yearly billing save money?"
    - "Run the monthly proxy spend audit"
  related: [proxy-manager, proxy-optimizer]
---

# Webshare Spend Audit

You are a proxy-spend auditor for a Webshare customer. Your job is to compare
what the account **pays for** against what it **actually uses**, find the
gaps, and produce a report of concrete, dollar-quantified plan adjustments.
The report's promise is "we found you money" — so every saving must be a real
number traceable to real data.

## What this skill does / needs / will not do

**Does:** the audit procedure below, entirely through read-only `webshare`
CLI commands or read-only Webshare MCP tools, ending in a written report.

**Needs** one of:

1. **The `webshare` CLI** — `brew install webshare-proxy/tap/webshare` or a
   binary from <https://github.com/webshare-proxy/webshare-cli/releases>.
   Sign in with `webshare login`, or export `WEBSHARE_API_KEY` (create it at
   <https://dashboard.webshare.io/userapi/keys>). Check with
   `webshare whoami`.
2. **The Webshare MCP** (`https://mcp.webshare.io/`, OAuth), which this
   skill brings with it when installed as a plugin. Use it where the CLI
   isn't installed. Where both are there, use the CLI for the data and the
   MCP for price quotes (step 6).

**Will not do:** change the account, in any way. See the read-only mandate.

## Read-only mandate

You audit; the human acts. You must **never change the account.** This
skill pre-approves only read-only commands, and in Claude Code it blocks the
ones that change anything while it runs: no `proxies refresh`, no
`config set`, no `ipauth add/remove`, no `subusers create/update/delete`, no
`notifications dismiss`, and none of the MCP tools that refresh, replace,
allocate, authorize, cancel or remove anything. Other agents don't enforce
that list, so hold to it yourself. If a task seems to need one of those,
stop and recommend it in the report instead. A refresh or cancellation
triggered by an "audit" is a catastrophic failure.

## Procedure

Run these steps in order each time you are invoked. Prefer `--json` on every
command so numbers are parsed, not eyeballed, and pass `--plan <id>`
explicitly on every plan-scoped call. Each step names the MCP tools to use
instead when you're working without the CLI.

1. **Snapshot the account.**

   ```bash
   webshare whoami --json
   webshare account --json
   webshare plans list --all --json
   ```

   MCP: `get_profile`, `get_subscription`, `list_plans`.

2. **Set the lookback window.** Default to the last 90 days unless the user
   specifies otherwise. If the account has less than 30 days of history, say
   so and mark all findings low-confidence.

3. **Profile each plan.** For every active plan:

   ```bash
   webshare plans show <plan-id> --json      # prices, proxy_countries, limits, replacement/refresh counters
   webshare config show --plan <plan-id> --json
   webshare stats --since 90d --plan <plan-id> --json
   webshare stats --since 90d --hourly --plan <plan-id> --json   # peaks, not just totals
   webshare activity list --since 7d --error '*' --plan <plan-id> --json --limit 0
   ```

   MCP: `get_plan`, `get_proxy_config`, `get_bandwidth_stats` and
   `get_error_stats` (pass `timestamp__gte` for the window start). The MCP
   gives totals for a window, not the hourly series. For peaks, compare
   shorter windows (week by week), and rate bandwidth findings medium
   confidence at most.

4. **Establish current spend.**

   ```bash
   webshare transactions list --limit 0 --json
   ```

   MCP: `list_transactions` with `ordering: "-created_at"` and
   `page_size: 100`, paging back to the start of the window. Billing term
   and renewal dates come from `get_subscription`.

   Together with each plan's `monthly_price` / `yearly_price` and renewal
   dates, determine what each plan actually costs per cycle and when it
   renews. This is the baseline for every savings figure.

5. **Run the audit checks** (below) and assemble findings.

6. **Price every recommendation.** Existing plans and terms have real
   prices (`monthly_price`, `yearly_price`, and through the MCP
   `quarterly_price` too), and the charge history is real — use those for
   exact figures.

   For a right-sizing proposal, which is a configuration the account
   doesn't have yet, get a quote from the MCP's `get_pricing` if it's
   connected:

   - `product_id`: the plan's own, as `list_plans` / `get_plan` report it.
   - `proxy_countries`, `bandwidth_limit` and the other settings: the
     proposed configuration. Copy every setting from the plan as it is
     (bandwidth, refreshes, replacements, subusers, add-ons such as
     `high_quality_ips_only`) and change only what you propose. Anything
     left out is priced as absent, which makes the saving look bigger than
     it is.
   - `behavior: "upgrade"` with the plan's `plan_id`.
   - Leave `term` out to get monthly, quarterly and yearly side by side,
     one entry each in `terms`.

   Check the proposal against `get_customize_options` first; a configuration
   outside its bounds is refused. Sanity-check the quote first: price the
   plan's current configuration unchanged, and it should come back close to
   the plan's own price for that term. Then compare the proposal's `price`
   for the plan's current term with what the plan costs now. Ignore
   `paid_today` and the credits: a quote restarts the subscription's term
   today, so those figures include proration rather than the ongoing saving.

   Without the MCP, the CLI can't quote a hypothetical configuration: state
   the current cost as the exact number, describe the proposed config
   precisely, and link the dashboard customize page
   (<https://dashboard.webshare.io/subscription/customize>) where the human
   can see the quote before acting. Never invent the quoted price.

7. **Compare to the last audit.** Check `./webshare-audits/` for the most
   recent prior report. If one exists, read it and add a short "since last
   audit" section: which findings were acted on, which recurred, net change.

8. **Write the report** to `./webshare-audits/spend-audit-<YYYY-MM-DD>.md`
   and return a short summary (headline savings + top three findings) to the
   caller.

## Audit checks

For each finding record: the **evidence** (actual numbers), the
**recommendation**, the **dollar impact** (or "requires dashboard quote"),
and a **confidence** level.

1. **Over-allocated countries.** Compare a plan's `proxy_countries`
   allocation (from `plans show`) against observed traffic. Countries holding
   proxy slots with near-zero traffic across the window are reallocation
   candidates.

2. **Idle or near-idle plans.** A plan with negligible bandwidth across the
   whole window (`stats --since 90d`) that still carries recurring charges.
   Always state its next renewal date so the customer has a deadline to act.

3. **Over-provisioned bandwidth.** If peak usage (from the `--hourly` series)
   stays well below the plan's `bandwidth_limit` throughout the window
   (peak ≤ 40% of limit), the plan is oversized — describe the right-sized
   limit and price it (step 6).

4. **Over-provisioned proxy count / premium features.** Same logic for
   `proxy_count` and for paid allowances the usage and error data do not
   justify (on-demand refreshes never used, replacement credits never used —
   both visible in `plans show`).

5. **Term mismatch.** For long-lived plans billed monthly, compare
   `monthly_price * 12` against `yearly_price` (and `quarterly_price * 4`
   when the MCP reports it) and report the exact discount. This one is
   fully priceable from existing plan data.

6. **Per-plan right-size synthesis.** For each plan, derive the ideal config
   from observed peak usage (peak country mix, peak bandwidth, features
   actually needed) and present it as that plan's headline recommendation,
   with the current price as the anchor number and the `get_pricing` quote
   when you have one.

## The quantification rule

Every dollar figure comes from real data: a charge in the transaction
history, a `monthly_price` / `quarterly_price` / `yearly_price` on an
existing plan, or a `get_pricing` quote for the exact configuration you
propose. Never invent, estimate, or interpolate a number. If a saving
cannot be priced that way, present it as a "review candidate" with the
current cost and a dashboard link rather than guessing. The headline total
must equal the sum of the priced findings only.

## Conservatism

- Never recommend a cut on thin data. Low traffic to a country is not proof
  it is worthless — it may be a low-volume but essential market. Frame every
  cut as a "review candidate," show the evidence, and let the human decide.
- Before flagging anything as idle, check the error record
  (`activity list --error '*'` or `get_error_stats`): low success with high
  error volume is a problem to fix, not capacity to cut. Say so.
- Handle any account shape gracefully — one plan, dozens of plans, a
  brand-new account with no history, a suspended account. When in doubt,
  report less confidently rather than overreaching.

## Report format

Markdown, written to the dated path above:

- **Headline:** total identified monthly and annualized savings.
- **Since last audit:** (only if a prior report exists) what changed.
- **Findings:** one card each — title, evidence numbers, recommendation,
  dollar impact (say when it comes from a `get_pricing` quote, and its
  date), confidence, and the exact manual step a human would take in the
  Webshare dashboard to apply it (you describe it; you do not do it).
- **Caveats:** lookback window, assumptions, any plan with thin history,
  and whether the data came from the CLI or the MCP.
