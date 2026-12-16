# Patchright

## What is Patchright?

[Patchright](https://github.com/Kaliiiiiiiiii-Vinyzu/patchright) is a fork of Playwright with
the same API. It removes markers that Playwright leaves in an automated browser, such as:

- the `navigator.webdriver` flag
- automation-related JavaScript properties
- traces of the Chrome DevTools Protocol connection

## When to use it

Offer patchright when a page renders or behaves differently under standard Playwright than
in a regular Chrome, for example when content or layout only appears in a regular browser.

It is not a way past CAPTCHAs, logins, or a site that refuses automated access. If a site
blocks the scraper, tell the user and point them to the site's terms instead of switching
to patchright to get around it.

## Python Setup

```bash
pip install patchright
python -m patchright install chromium
```

Drop-in replacement -- just change the import:

```python
# Standard playwright
# from playwright.async_api import async_playwright

# Patchright
from patchright.async_api import async_playwright
```

### Fallback pattern (Python)

```python
try:
    from patchright.async_api import async_playwright
except ImportError:
    from playwright.async_api import async_playwright
```

## Node.js Setup

```bash
npm install patchright
npx --no patchright install chromium   # the copy npm just installed
```

Drop-in replacement -- just change the require:

```javascript
// Standard playwright
// const { chromium } = require("playwright");

// Patchright
const { chromium } = require("patchright");
```

### Fallback pattern (Node.js)

```javascript
let playwright;
try {
  playwright = require("patchright");
} catch {
  playwright = require("playwright");
}
```

## Proxies

Patchright takes the same `proxy` launch and context options as Playwright, so the proxy
wiring in `PROXY_SETUP.md` works unchanged.

## Checking which browser is running

To confirm the generated scraper picked up patchright rather than falling back to
Playwright, evaluate `navigator.webdriver` in the page: it is `true` under Playwright and
`false` or `undefined` under patchright.
