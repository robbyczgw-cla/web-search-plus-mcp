# DonSeTch local provider

Web Search Plus can use [DonSeTch](https://github.com/dondai44423/donsetch)
as a separately installed provider for web search and Markdown extraction.
We verified extraction on Linux x64 with 4.10.5, 5.7.13, 5.7.14 and 5.7.15.
The install example uses 4.10.3, the reference version for the full adapter.
DonSeTch is an independent AGPL-3.0-only project. Web Search Plus
does not bundle, copy, or redistribute its binary.

The WSP adapter starts the configured DonSeTch executable as a local stdio MCP
process and calls its `web_search` and `web_fetch` tools. Responses are
normalized into the normal WSP source-only result envelopes. DonSeTch remains
explicit-only by default; installing it does not silently change automatic
routing or fallback.

## Install DonSeTch separately

The upstream project distributes a platform binary through npm:

```bash
npm install -g donsetch@4.10.3
command -v donsetch
donsetch --version
donsetch doctor
```

The executable must be available to the MCP process, not only to an interactive shell.

For Linux browser escalation, DonSeTch may require a usable Chromium/Chrome
installation and Xvfb. The WSP integration has not been declared browser-
verified on Linux hosts without that infrastructure.

## Configure the MCP process

Set the absolute executable path in the environment used by the standalone MCP
process. Do not put API keys in the WSP repository:

```bash
export DONSETCH_BIN="$(command -v donsetch)"
```

For a persistent deployment, add the path to the service/container environment
that launches `web-search-plus-mcp serve`. `DONSETCH_BIN` is a path, not a
network URL or API credential.

## Use DonSeTch explicitly

```python
web_search(
    query="Hermes Agent documentation",
    provider="donsetch",
    count=5,
)

web_extract(
    urls=["https://example.com"],
    provider="donsetch",
)
```

The adapter supports source search and Markdown extraction. Each extraction
session reads the `web_fetch` schema from `tools/list` once for the whole batch.
DonSeTch 4.x can accept `media` and `tier`. On 5.7.13–5.7.15, the adapter omits
both and maps `tier` values `auto`, `1` and `2` to `tier2` values `auto`, `off`
and `force`. The `render_js` option requests `force`. Asking for images does
not enable OCR. Raw HTML and non-Markdown output require another provider.

If you explicitly choose DonSeTch and it rejects the arguments with
`fetch.invalid`, the affected URL stops there. A missing `web_fetch` schema
reports `donsetch_fetch_contract_failed`. Other failures, such as a timeout,
can still trigger fallback to another configured provider.

To deliberately allow DonSeTch in automatic routing after measuring it locally:

```bash
web-search-plus-mcp config set-auto-allow donsetch on
```

To return it to explicit-only mode:

```bash
web-search-plus-mcp config set-auto-allow donsetch off
```

## Migration from Hound

Web Search Plus 4.0 removes the Hound provider. Remove Hound-specific settings
and replace them with the DonSeTch executable path:

```bash
unset HOUND_MCP_URL
export DONSETCH_BIN="$(command -v donsetch)"
```

Change `provider="hound"` to `provider="donsetch"`. A Hound HTTP sidecar is no
longer read by WSP, and `HOUND_MCP_URL` has no effect in version 4.0.

## Tested version

DonSeTch 4.10.3 is the tested version; status reports `tested` for it and `compatible_unverified` for other parsed versions. The 4.7.0+ result shape remains supported. DonSeTch is installed separately and is not bundled in this package.

## Boundaries and attribution

- DonSeTch is installed and operated separately from Web Search Plus.
- DonSeTch's AGPL-3.0-only license remains applicable to that independent
  component; review its terms for your deployment.
- Search queries and fetched URLs still reach public search engines or target
  sites. Local control-plane execution does not mean offline or anonymous.
- WSP owns the routing, normalization, error envelope, cache, and receipt
  boundary; DonSeTch owns its local retrieval engine and runtime state.
- In the standalone MCP package, DonSeTch calls get a 195-second outer
  subprocess budget per URL, covering the adapter's 180-second stdio timeout;
  this also applies when `auto_allow` explicitly enables DonSeTch. Other
  provider budgets remain unchanged.
- This integration was tested against DonSeTch 4.10.3 for stdio MCP
  initialization, Search, Fetch, and structured error handling. Successful
  browser/anti-bot execution remains an environment-dependent open gate.
