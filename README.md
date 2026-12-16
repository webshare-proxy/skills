# Webshare Skills

The official catalog of [Agent Skills](https://agentskills.io/) for
[Webshare](https://www.webshare.io/) proxies. Works with Claude Code, Cursor,
and any agent that supports the open Agent Skills standard.

| Skill | Category | Purpose |
|---|---|---|
| [`proxy-manager`](./skills/proxy-manager) | proxy-management | Manage a Webshare account with the `webshare` CLI: list/download proxies, build proxy URLs, IP allowlists, config, usage, buying more |
| [`proxy-optimizer`](./skills/proxy-optimizer) | proxy-management | Test your proxies against a specific target site, find blocked IPs by country/ASN/subnet, and replace exactly those |
| [`scraper`](./skills/scraper) | scraping | Build production-ready Playwright scrapers (Python or Node.js) with proxy support, an optional patchright browser, and data storage |
| [`spend-audit`](./skills/spend-audit) | cost-optimization | Read-only audit of what you pay for vs. what you use, with dollar-quantified right-sizing recommendations |

## What is a skill?

A skill is a folder with a `SKILL.md` — instructions an agent loads when a
matching task comes up, plus any helper scripts and reference docs it needs.
Installing one teaches your agent a Webshare workflow: it knows which
commands to run, what to confirm with you first, and what it must not do.

## Installation

With the [skills CLI](https://github.com/vercel-labs/skills) (Claude Code,
Cursor, and any agent supporting the Agent Skills standard):

```bash
npx skills add webshare-proxy/skills            # pick interactively
npx skills add webshare-proxy/skills --skill proxy-manager
npx skills add webshare-proxy/skills --skill proxy-optimizer
npx skills add webshare-proxy/skills --skill scraper
npx skills add webshare-proxy/skills --skill spend-audit
```

Or install the whole catalog as a Claude Code plugin — skills become
`/proxy-manager`-style shortcuts and also trigger automatically:

```
/plugin marketplace add webshare-proxy/skills
/plugin install webshare@webshare
```

### Other agents

The repository is also a [Gemini CLI](https://geminicli.com/) extension
(`gemini-extension.json`), which asks for your API key on install:

```bash
gemini extensions install https://github.com/webshare-proxy/skills
```

GitHub Copilot CLI reads its own manifest (`.github/plugin/plugin.json`), which
loads the same skills and MCP server:

```bash
copilot plugin marketplace add webshare-proxy/skills
```

### The Webshare MCP server

Installed as a Claude Code plugin or a Gemini CLI extension, the catalog also
connects the hosted [Webshare MCP server](https://apidocs.webshare.io/mcp)
(`https://mcp.webshare.io/`). You sign in to it with your Webshare account
through OAuth the first time it is used.

The skills use the CLI where it's installed and the MCP server where it
isn't, so they also work in Claude apps that have no shell for the CLI:

- `proxy-manager` and `spend-audit` work with either one.
- `proxy-optimizer` always uses the MCP server to replace individual blocked
  IPs, which the CLI can't do yet. Without the CLI, it tests a sample of up
  to 25 proxies an hour through the MCP instead of the whole pool.
- `spend-audit` uses the MCP server's price quotes to put a number on
  right-sizing proposals.
- `scraper` needs a local Python or Node runtime and the Playwright MCP
  server either way.

## Prerequisites

Where there's a shell, the skills drive the official [`webshare` CLI](https://github.com/webshare-proxy/webshare-cli):

```bash
brew install webshare-proxy/tap/webshare   # or grab a release binary
webshare login                             # sign in through the browser
webshare whoami                            # verify
```

`webshare login` keeps the login in your system keychain. An API key from
<https://dashboard.webshare.io/userapi/keys>, exported as `WEBSHARE_API_KEY`,
works too and takes precedence.

A Webshare account comes with 10 free proxies, no card required —
[sign up](https://www.webshare.io/).

Every skill states its own prerequisites (and what it will **not** do) at the
top of its `SKILL.md`.

## What the skills run, send and fetch

- **The `webshare` CLI**, where it's installed. Every skill calls it
  (`scraper` only to get proxy URLs). It uses your stored `webshare login`,
  or `WEBSHARE_API_KEY` from your environment, and sends those credentials
  only to the Webshare API (`proxy.webshare.io`), the same as when you run
  the CLI yourself.
- **The Webshare MCP server** (`https://mcp.webshare.io/`), when installed as a
  plugin or extension, or connected yourself. The skills use it where the CLI
  isn't installed, and for per-IP replacement and price quotes. It
  authenticates with OAuth, and you choose read or write access on the
  consent screen.
- **`proxy-optimizer`** sends a test request to the target site you name
  through each of your proxies, to find the ones that are blocked. Without
  the CLI, Webshare sends those test requests for you through the MCP
  server. Replacing IPs uses your plan's replacement credits and always runs
  as a dry run first, for you to confirm.
- **`proxy-manager`** can open a pre-filled checkout page on
  `dashboard.webshare.io` in your browser when you ask to buy more proxies.
  It never pays for anything: you review and complete the purchase yourself.
- **`scraper`** writes a project to your disk, installs its packages
  (Playwright or patchright) from PyPI or npm when you ask it to run the
  project, and loads the site you give it in a browser, through your proxies.
  The scrapers it generates send an `X-Webshare-Source` header with every
  request to the sites they scrape, naming the skill and the model that wrote
  the scraper (for example `WebshareSkill/1.0 (LLM; Claude/Opus-4.7)`). It is
  set once, in the generated browser setup.
- **`spend-audit`** is read-only: it only pre-approves read-only commands,
  and in Claude Code every CLI command and MCP tool that changes the account
  is blocked while it runs (`disallowed-tools`).

Nothing else leaves your machine.

## Privacy and support

- Privacy policy: <https://www.webshare.io/privacy-policy>
- Support: [support@webshare.io](mailto:support@webshare.io)

## Contributing

See [CONTRIBUTING.md](./CONTRIBUTING.md). In short: one directory per skill,
`SKILL.md` with the required frontmatter, author against `webshare` CLI
commands and Webshare MCP tools (not raw HTTP), and make CI pass.

## License

MIT, see [LICENSE](./LICENSE).
