---
name: proxy-manager
version: "2.2"
description: >
  Manage Webshare proxies with the webshare CLI or the Webshare MCP: list
  active proxies, dump the proxy list to a file, refresh rotating pools, read
  and update proxy config, manage IP allowlists, build proxy URLs, inspect
  subscription plans and usage, and kick off an express-checkout flow to buy
  more proxies. Use when the user wants to work with webshare.io proxies —
  not scraping, just provisioning and ops.
license: MIT
allowed-tools: Read, Write, Edit, Bash(webshare whoami *), Bash(webshare account *), Bash(webshare ip *), Bash(webshare plans *), Bash(webshare proxies list *), Bash(webshare proxies download *), Bash(webshare proxies replaced *), Bash(webshare proxy-url *), Bash(webshare config show *), Bash(webshare ipauth list *), Bash(webshare stats *), Bash(webshare activity *), Bash(webshare transactions *), Bash(webshare subusers list *), Bash(webshare notifications list *), Bash(python scripts/express_checkout.py *), Bash(python3 scripts/express_checkout.py *), Bash(open *), Bash(xdg-open *)
argument-hint: "[action]"
metadata:
  category: proxy-management
  long-description: >
    Day-to-day Webshare account operations from your agent, built on the
    official webshare CLI, or on the Webshare MCP where the CLI isn't
    installed. Identify the right plan, list or download proxies in the
    format your tools expect, build ready-to-use proxy URLs with country
    targeting and sticky sessions, manage the IP allowlist for
    credential-less use, watch usage and failures, refresh a burned pool,
    and open a pre-filled express-checkout page when you need more capacity.
  tags: [proxies, provisioning, plans, ip-auth, proxy-urls, cli]
  install: npx skills add webshare-proxy/skills --skill proxy-manager
  example-prompts:
    - "List my Webshare proxies and save them to proxies.txt"
    - "Authorize this machine's IP so my tools can use proxies without credentials"
    - "Give me five sticky-session US proxy URLs for a worker pool"
    - "What failed in my proxy traffic over the last hour?"
    - "Refresh my proxy list — too many IPs are getting blocked"
    - "Buy 100 more dedicated datacenter proxies"
  related: [proxy-optimizer, spend-audit, scraper]
---

# Webshare Proxy Manager

You help the user manage their Webshare proxy account through the `webshare`
CLI, or through the Webshare MCP where the CLI isn't available: list proxies,
refresh the pool, configure auth, build proxy URLs, watch usage, and purchase
more capacity via the express-checkout flow.

## What this skill does / needs / will not do

**Does:** everything in the workflow below.

**Needs** one of:

1. **The `webshare` CLI** (preferred where there is a shell). Install with
   `brew install webshare-proxy/tap/webshare`, or download a binary from
   <https://github.com/webshare-proxy/webshare-cli/releases>. Sign in with
   `webshare login`, which opens the browser and keeps the login in the
   system keychain, or export an API key from
   <https://dashboard.webshare.io/userapi/keys> as `WEBSHARE_API_KEY`.
   Check with `webshare whoami`.
2. **The Webshare MCP** (`https://mcp.webshare.io/`, OAuth). Installed as a
   plugin, this skill brings it with it. It covers most actions; the table
   below says which ones need the CLI.

Either way, a Webshare account: sign up at <https://www.webshare.io/>
(10 free proxies, no card required).

**Will not do:**

- **Targeted replacement of individual proxies** — the CLI has no
  per-proxy replacement command. `webshare proxies refresh` replaces the
  *entire* list; for replacing specific blocked IPs point the user at the
  sibling `proxy-optimizer` skill or the dashboard.
- **Headless purchases** — checkout always finishes in the browser; the
  express-checkout script only pre-fills the page.
- Scraping. That's the `scraper` skill.

## Workflow

### Step 0: Pick the interface

If `webshare whoami` works, use the CLI. If the `webshare` command isn't
there but the Webshare MCP tools are (`list_plans`, `list_proxies`, …), use
those. If neither is available, tell the user how to get one (see **Needs**)
and stop.

### Step 1: Identify the target plan

Webshare accounts can own multiple plans simultaneously. Before any action
that touches proxies, config, or IP allowlists, list the plans:
`webshare plans list` (CLI) or `list_plans` (MCP).

If there is more than one active plan, show the list (id, type, proxy count,
status) and ask which plan to operate on (use AskUserQuestion), then pass
`--plan <id>` (CLI) or `plan_id` (MCP) on every subsequent call. If there is
exactly one plan you can skip asking — but still pass it explicitly so the
intent is obvious in the command history. `webshare plans show <plan-id>` or
`get_plan` gives full detail.

### Step 2: Run the action

Ask which action the user wants (use AskUserQuestion if unclear):

- **plans** — `webshare plans list` / `webshare plans show <plan-id>`
- **list** — `webshare proxies list --plan <id>` (filters: `--country us,fr`,
  `--mode direct|backbone`; formats: `--format txt|csv|json`). It stops at
  100 proxies unless you pass `--limit 0`; say so when the list is cut.
- **download** — `webshare proxies download --plan <id> -o proxies.txt`
  writes the whole list, rendered by the server in one request, as the
  standard `address:port:username:password` lines most tools accept
  (`--auth sourceip` for IP-auth setups, `--country us,fr` to filter).
  `webshare proxies list --plan <id> --limit 0 > proxies.txt` does the same
  page by page.
- **proxy-url** — `webshare proxy-url` builds ready-to-use connection URLs:
  `--country us --rotate` for per-request rotation, `--sessions 5` for a
  sticky-session worker pool, `--session <id>` to pin one.
- **config** — `webshare config show` / `webshare config set` (`--username`,
  `--password`, `--request-timeout`, `--idle-timeout`)
- **ipauth** — `webshare ipauth list` / `webshare ipauth add --current` (or an
  explicit IP) / `webshare ipauth remove <id-or-ip>`
- **stats** — `webshare stats --since 24h` (or `--hourly`);
  `webshare activity list --error '*'` shows recent failed requests
- **refresh** — `webshare proxies refresh` replaces the whole list;
  `webshare proxies replaced` shows past replacements and successors
- **buy** — open an express-checkout URL in the browser (see below)

Read `references/CLI.md` for the full flag reference and JSON output notes.

#### Through the Webshare MCP

| Action | MCP tool | Notes |
|---|---|---|
| plans | `list_plans`, `get_plan` | |
| list | `list_proxies` | 100 per page at most; page through `page` for the rest |
| download | `list_proxies` + `get_proxy_config_status` | The addresses come from `list_proxies`, the plan's shared username and password from `get_proxy_config_status`. Write them straight to the file the user asked for; don't repeat the password in chat |
| proxy-url | — | CLI only, or the dashboard's proxy list |
| config | `get_proxy_config` | Reading only; changing it needs the CLI or the dashboard |
| ipauth | `list_ip_authorizations`, `create_ip_authorization`, `delete_ip_authorization` | `create` needs the IPv4 address itself, so ask the user for theirs. In a cloud or sandboxed session, the shell's public IP is not the user's machine. `delete` takes the authorization's `id` |
| stats | `get_bandwidth_stats`, `get_error_stats` | Filter with `timestamp__gte` / `timestamp__lte` |
| refresh | `refresh_proxy_list` | Same confirmation as the CLI |
| replaced | `list_replaced_proxies` | |
| subusers | — | CLI only |
| buy | `get_pricing` (optional) | Quote the configuration first with `behavior: "add"` if the user wants a price, then use the checkout script |

### Buying proxies (express-checkout)

Use `scripts/express_checkout.py`. It builds a dashboard URL with the right
query string and opens it in the default browser. Six presets are supported:

- `datacenter-shared` / `datacenter-semidedicated` / `datacenter-dedicated`
- `isp-shared` / `isp-semidedicated` / `isp-dedicated`  (static residential)
- `residential`  (rotating residential, shared only)

Ask the user for preset, proxy count, bandwidth (GB, datacenter/ISP only), and
countries (dict of ISO codes → count, or `ZZ` for any). Example:

```
python scripts/express_checkout.py datacenter-dedicated \
  --count 75 --bandwidth 5000 --countries ZZ=75
```

The script prints the URL and opens the browser. Where there's no browser
to open (a remote or sandboxed session), add `--no-open` and give the user
the printed link. The user completes checkout manually in the dashboard —
there is no headless purchase path.

## Key principles

- **Never print credentials.** The CLI keeps its login in the system
  keychain or reads `WEBSHARE_API_KEY` from the environment; never echo
  either or paste them into commands. Treat proxy passwords the same way.
- **Confirm before mutations, in chat.** `webshare proxies refresh` (or
  `refresh_proxy_list`) consumes an on-demand refresh and replaces every
  proxy, so always confirm with the user first. Same care for
  `config set`, `ipauth remove`, `subusers delete` and their MCP
  equivalents. The CLI can't prompt in an agent's shell: without a terminal
  it refuses with "pass --yes in non-interactive use". So ask in chat, and
  only once the user has said yes, run the command with `--yes`. These
  commands are left out of this skill's pre-approved tools, so Claude Code
  asks for permission before running them as well.
- **Prefer `--json` when you need to parse.** Every command supports it, and
  piped output is machine-readable automatically.
- **Country codes are ISO 3166-1 alpha-2.** `ZZ` means "any country".
- **Residential plans are backbone-only.** If `proxies list` returns nothing,
  try `--mode backbone` or `webshare proxy-url`.
