# 🔍 web-search-plus-mcp

[![PyPI version](https://img.shields.io/pypi/v/web-search-plus-mcp.svg)](https://pypi.org/project/web-search-plus-mcp/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![MCP](https://img.shields.io/badge/MCP-compatible-green.svg)](https://modelcontextprotocol.io/)
[![CI](https://github.com/robbyczgw-cla/web-search-plus-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/robbyczgw-cla/web-search-plus-mcp/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)
[![Glama](https://glama.ai/mcp/servers/robbyczgw-cla/web-search-plus-mcp/badge)](https://glama.ai/mcp/servers/robbyczgw-cla/web-search-plus-mcp)

**Give your AI app better web search and clean page reading.** Connect Claude Desktop, Cursor or another MCP client to `web_search` for source links and `web_extract` for page text.

[Client configuration](#client-setup) · [Tool reference](#tool-reference) · [Hermes plugin](https://github.com/robbyczgw-cla/hermes-web-search-plus)

`web-search-plus-mcp 5.2.0` · [Release notes](docs/RELEASE_5_2_0.md) · [Changelog](CHANGELOG.md)

## 🚀 Quick Start

With `uvx` available, check which providers the terminal can see.

```bash
uvx web-search-plus-mcp status
```

1. Add the [stdio configuration](#client-setup) to your MCP client. Set one provider key in its private `env` block. Brave covers search. Exa and Tavily also read pages.
2. Restart the client. It launches the server over stdio. Running `uvx web-search-plus-mcp` directly waits for a client request.
3. Ask your app to **use web_search to find the official Python asyncio documentation and return the link**.

The terminal check cannot see keys stored only in your app. For the standalone commands below, install with `pip install web-search-plus-mcp` or prefix each command with `uvx`.

## ✨ What it does

- **15 search providers** — use one service or let Web Search Plus choose
- **9 page-reading providers** — turn web pages into clean text
- **Automatic fallback** — try another provider when the first one fails
- **Real sources** — keep the links and text the result came from
- **Research mode** — search several providers for broader questions
- **Optional details** — see which provider ran and how the result was found
- **Simple setup tools** — check your config and create a starter setup
- **Optional local search** — connect a separately installed DonSeTch executable through the WSP provider adapter

## 🧭 Easier onboarding

Check configured providers:

```bash
web-search-plus-mcp status
```

List providers or presets:

```bash
web-search-plus-mcp list providers
web-search-plus-mcp list presets
```

Write a starter `.env` template and print a canonical MCP stdio snippet:

```bash
web-search-plus-mcp setup --preset starter
```

The recommended starter preset is **Brave + Serper + Exa + Linkup**, matching the automatic router's first choices and adding extraction. One key is enough to start; Brave covers most searches.

`setup` prints the absolute template path and the exact `.env` files this installation reads at startup (also available as `server_env_files` and `env_file_auto_loaded` with `--json`). An arbitrary current-directory `.env` is a template only: copy its keys into the MCP client's `env` block or one of those server files, then restart the server. A separate `uvx` installation can have different package paths; the client `env` block works across installations.

## 🧩 Agent Plugins package

This repository also contains a portable [Agent Plugins 1.0](https://agent-plugins.org/) package for clients that support the standard. The root [`plugin.json`](plugin.json) describes the plugin and [`mcp.json`](mcp.json) connects the MCP server through the published PyPI package.

The portable configuration uses `uvx` with an exact `web-search-plus-mcp` version pin. Install [uv](https://docs.astral.sh/uv/) first, then load this repository as an Agent Plugin in a compatible client such as VS Code, Cursor, GitHub Copilot, ChatGPT/Codex, or Kiro. Provider credentials are deliberately not stored in the plugin manifest; provide the required environment variables through the client or process environment.

The Agent Plugins format defines packaging and loading, not a central marketplace. Client-specific discovery and distribution remain outside the portable package contract.

`status` returns a non-zero exit code when no search provider is configured, which makes it usable as a config check in scripts.

Persistent routing preferences live in `config.json` rather than `.env`:

```bash
web-search-plus-mcp config show
web-search-plus-mcp config set-default you        # strict fixed-provider mode
web-search-plus-mcp config set-routing on         # restore auto-routing
web-search-plus-mcp config set-priority brave,serper,exa,linkup,you,firecrawl,tavily,parallel,keenable
web-search-plus-mcp config set-extract-priority serper,tavily,exa,linkup,parallel,firecrawl,you,keenable
web-search-plus-mcp config set-fallback serper
web-search-plus-mcp config disable parallel
web-search-plus-mcp config enable parallel
web-search-plus-mcp config set-auto-allow parallel on
web-search-plus-mcp config set-threshold 0.45
web-search-plus-mcp config reset --yes
```

Use `--config-path /path/to/config.json` or `WEB_SEARCH_PLUS_CONFIG=/path/to/config.json` for isolated MCP host installs. Provider secrets stay in environment variables; routing behavior stays in `config.json`. Search and extraction priorities are independent. If an extraction priority lists only selected providers, the remaining extract-capable providers are appended in the public registry order.

Config edits validate the whole candidate with the engine before writing. Invalid changes exit nonzero and leave the file intact; `config reset --yes` explicitly resets it and keeps a backup. Both legacy `default_provider` and `defaults.provider` are read, with the top-level key taking precedence; `set-default` synchronizes both. `set-priority` selects custom order; set `auto_routing.order` to `measured` in the file to restore measured ordering. `set-threshold` remains accepted for compatibility but has no effect since 5.0.

Other presets:

- `lean` — Brave + Linkup
- `starter` — Brave + Serper + Exa + Linkup
- `search` — Brave + Serper + Exa + Tavily + Firecrawl + Linkup
- `extract` — Linkup + Firecrawl + Tavily
- `all` — every supported provider env var

`minimal` remains accepted as an alias for `lean` and prints a notice on stderr.

## 🤖 Grok Build plugin

This repository is also a [Grok Build](https://github.com/xai-org/plugin-marketplace) plugin. Grok reads `.mcp.json` (the same pinned `uvx` server as above), `skills/web-search-plus/SKILL.md` (when and how to use `web_search` and `web_extract`), and `.grok-plugin/plugin.json` (metadata).

Install directly from the repository:

```bash
grok plugin install robbyczgw-cla/web-search-plus-mcp
```

Or pick **web-search-plus** from the marketplace (`/plugin` inside Grok Build). [uv](https://docs.astral.sh/uv/) must be installed; provider keys come from your environment, the plugin ships none. Check with `grok mcp doctor`.

<a id="client-setup"></a>

## ⚙️ MCP host config

Canonical stdio snippet for Claude Desktop, Cursor, NanoBot, or Hermes native MCP:

```json
{
  "mcpServers": {
    "web-search-plus": {
      "command": "uvx",
      "args": ["web-search-plus-mcp"],
      "env": {
        "BRAVE_API_KEY": "replace-with-your-key"
      }
    }
  }
}
```

Common places to paste this snippet:

- Claude Desktop macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Claude Desktop Windows: `%APPDATA%\\Claude\\claude_desktop_config.json`
- Claude Desktop Linux: `~/.config/Claude/claude_desktop_config.json`
- Cursor: project/user MCP config using the same `mcpServers` shape
- Hermes native MCP: `~/.hermes/config.yaml` under `mcp_servers` with equivalent command/env fields

Keep the key in private user settings. For file-based setup, run `web-search-plus-mcp setup --preset starter` and use one of the server paths it prints. Restart the server after changing keys.

## 🔌 MCP protocol compatibility

The server uses MCP Python SDK v2 and keeps the stdio boundary dual-era compatible:

- modern clients negotiate the stateless MCP `2026-07-28` protocol through `server/discover`
- legacy handshake clients continue to negotiate MCP `2025-11-25`

The package exposes stdio only; the specification's Streamable HTTP session removal, subscriptions, OAuth changes, tasks, and multi-round-trip requests do not alter the two-tool Web Search Plus surface. Both protocol paths are covered by real subprocess tests.

Both tools declare `readOnlyHint: true`, `destructiveHint: false`, `idempotentHint: true` and `openWorldHint: true`, so clients that honor tool annotations can treat them as read-only (for example, retry them safely after a reconnect). Their input schemas set `additionalProperties: false`: a misspelled or unknown argument fails with `INVALID_PARAMS` instead of being silently ignored.

`web_search` with `mode: "research"` sends `notifications/progress` (providers searched, search complete, sources extracted, finalizing) when the request carries `_meta.progressToken`, and never without one. Progress comes from the in-process engine; with `WSP_FORCE_SUBPROCESS=1` research runs silently.

## 🔎 Search Providers

- **You.com** — fast source-result provider for current and multilingual search
- **Serper** — Google-style facts, news, shopping, local queries
- **Exa** — semantic discovery, GitHub/docs, arXiv/academic, and OSS discovery
- **Firecrawl** — web search plus scrape-ready content
- **Parallel** — LLM-ready web search with long excerpts; joins automatic routing when a key is configured (`PARALLEL_API_KEY`)
- **Tavily** — research and analysis
- **Linkup** — source-backed grounding/citations
- **Brave** — independent web index; the automatic router's first choice for most searches (`BRAVE_API_KEY`)
- **SearXNG** — privacy-first self-hosted meta-search
- **SerpBase** — explicit-only Google SERP API (`SERPBASE_API_KEY`, `auto_allow=false`)
- **Querit** — explicit-only multilingual, real-time AI search (`QUERIT_API_KEY`, `auto_allow=false`)
- **Keenable** — independent web index with search and extraction (`KEENABLE_API_KEY`, or opt-in keyless public tier; off by default)
- **DonSeTch** — explicit-only local Search/Fetch provider through a separately installed stdio executable (`DONSETCH_BIN`)
- **Octen via Monid** — explicit-only source-result web search with native recency and domain filters (`MONID_API_KEY`, `auto_allow=false`)
- **TinyFish** — explicit-only BYOK source-result search (`TINYFISH_API_KEY`, `auto_allow=false`)

### Octen source search via Monid

The adapter executes Octen's `/search` endpoint through [Monid's documented HTTP API](https://docs.monid.ai/api/run.html) for ranked links and highlights. It explicitly disables full-content retrieval and does not call Octen's answer or Broad Search APIs. Configure `MONID_API_KEY` from [Monid](https://app.monid.ai/access/api-keys), then select `provider="octen"`; automatic routing remains unchanged unless you deliberately enable `auto_allow`. Access and billing use Monid's prepaid wallet; see Monid for current pricing and terms.

### TinyFish source search

Configure your own `TINYFISH_API_KEY` and select `provider="tinyfish"`. TinyFish is explicit-only by default. Use `web-search-plus-mcp config set-auto-allow tinyfish on` to opt in to automatic search. Web Search Plus MCP does not provide, pool, proxy, or share TinyFish credentials. Review the [TinyFish Search API reference](https://docs.tinyfish.ai/search-api/reference) and [TinyFish Terms](https://www.tinyfish.ai/terms) before use: the published Terms grant broad rights over Customer Data, including queries, for analysis, training, fine-tuning, evaluation, and model improvement. This integration therefore treats TinyFish as high risk and makes no no-training claim.

## 📄 Extract Providers

- **Tavily** — public default first choice; fastest reliable extraction in the v2.1 benchmark
- **Exa** — fast contents API, strong for docs/academic pages
- **Linkup** — clean markdown and source-grounded fetches
- **Parallel** — docs-focused fallback with full-content defaults of 60k characters per result / 120k total
- **Firecrawl** — robust scrape fallback, useful for JS-heavy/blocked pages
- **You.com** — LLM-ready snippets/content where available
- **Keenable** — keyed or explicitly opted-in public extraction
- **Serper** — fast webpage scraper extraction
- **DonSeTch** — explicit-only local Markdown fetch through a separately installed stdio executable

`auto_routing.extract_provider_priority` can override the auto-extraction order without changing search routing. Explicit provider calls still try the requested provider first.

### Keenable keyless public access

Keenable exposes authenticated endpoints via `KEENABLE_API_KEY`. It also has keyless `/public` endpoints, but those are **opt-in and disabled by default**. Without a key, Keenable is treated as unconfigured unless you explicitly enable public egress:

```json
{ "keenable": { "allow_public": true } }
```

or set:

```bash
KEENABLE_ALLOW_PUBLIC=1
```

Use an API key for private or production use. The public endpoint sends queries and fetched URLs to a shared unauthenticated service and remains near the tail of the public default fallback order unless the operator configures a different extraction priority.

### DonSeTch local provider

[DonSeTch](https://github.com/dondai44423/donsetch) 4.2.9 is an independent
AGPL-3.0-only project. It is not bundled with this package. Web Search Plus
starts the separately installed executable as a stdio MCP process using
`DONSETCH_BIN` and projects its `web_search` and `web_fetch` results into the
normal source-only envelopes.

DonSeTch remains `explicit-only` unless the operator enables `auto_allow`. The
adapter was tested for stdio initialization, Search, Fetch, and structured
errors; browser-based retrieval depends on the host environment and is not
guaranteed.

See the [DonSeTch setup and security guide](docs/DONSETCH.md) for installation,
configuration, licensing, migration, and tested boundaries.

### Private/internal extraction target guard

`web_extract` blocks user-supplied target URLs that point at private or internal networks before any provider is called. This covers loopback, RFC1918, CGNAT/shared-address ranges, IPv6 local/mapped-private ranges, multicast, cloud metadata hosts, and hostnames resolving to private/internal IPs.

Operator-configured provider endpoints are separate: local Firecrawl-compatible backends can still run on `127.0.0.1` through provider config. If you intentionally need to extract trusted intranet URLs, opt in explicitly:

```json
{ "extract": { "allow_private_urls": true } }
```

Leave this off for public/agent-controlled URL extraction.

### GroktoCrawl / local Firecrawl-compatible backends

The Firecrawl provider can target a local Firecrawl-v2-compatible backend by overriding its search and scrape URLs in `config.json`. For example, a local [GroktoCrawl](https://github.com/groktopus/groktocrawl) instance listening on `127.0.0.1:8080` can be used without adding a separate provider:

```json
{
  "firecrawl": {
    "api_url": "http://127.0.0.1:8080/v2/search",
    "scrape_url": "http://127.0.0.1:8080/v2/scrape"
  }
}
```

Keep `FIRECRAWL_API_KEY` configured if your backend enforces bearer authentication; local development instances may ignore the header. This does not make GroktoCrawl the default and does not claim coverage for every Firecrawl endpoint.

<a id="tool-reference"></a>

## 🛠 MCP Tool Reference

This MCP server exposes exactly two stable, source-only tools: `web_search` and `web_extract`. Use `web_search` for source discovery and let the MCP host synthesize from those sources when needed; the server itself does not generate answers or truth claims.

The Hermes plugin exposes the same stable capability as `web_search_plus` and `web_extract_plus`; the names differ because MCP and Hermes use different tool surfaces.

### Response detail (both tools)

Both tools return one JSON `TextContent`. Both accept `detail="compact"` or `detail="full"`. Search also accepts `detail="links"` on individual calls. Selection order is **argument > `WEB_SEARCH_PLUS_MCP_DETAIL` environment variable > `mcp.detail` in config.json > `"compact"`**. Environment and config defaults accept only compact and full. The tool schema deliberately has no fixed default, so clients can omit the argument and inherit the server setting.

For clients that cannot pass `detail`, put `WEB_SEARCH_PLUS_MCP_DETAIL=full` in the server process environment or the MCP client's `env` block, or add this to the existing config file (selected by `WEB_SEARCH_PLUS_CONFIG`):

```json
{"mcp": {"detail": "full"}}
```

`full` preserves the 5.1.2 response structure, including `contract_version`, observations, provider attempts, routing receipts, policy actions, dedup clusters, source diversity and requested quality reports. Clients that parse those fields must opt in to `full`. Routing, provider calls, caching and extraction limits are unchanged.

`compact` includes `detail: "compact"` and a hint for requesting the full contract. Search keeps titles, URLs, snippets, publication dates when available, and small source-type and fetch-priority labels. It also includes a short routing summary (failed or empty providers before the serving provider, excluding cancelled hedges), cache hits/age, short warning strings, and research providers merged. Research page counts are included only when extraction receipts provide a count; today's canonical search response may omit them. `quality_report: true` requires `detail: "full"` to return the detailed report. Failures keep `status: "failed"`, a short error, provider reasons, setup instructions and environment-variable names; MCP `isError` remains true.

Compact extraction keeps one result per requested URL, in request order, with `url`, `requested_url`, `title`, bounded `content`, per-URL errors, requested spans and `full_text` storage references when present. A truncated page reports whether storing its full text succeeded; successful storage retains its reference, character count and checksum. Compact mode does not expose unbounded observation text.

### `web_search`

For a shortlist of sources, try this search on the development branch.

```json
{"query":"Python asyncio TaskGroup official documentation","count":3,"detail":"links"}
```

The links view keeps titles, URLs, dates when available, cache status and warnings. Omit `detail` to see snippets with the default server settings. Changing the view can reuse a cached search. Research mode still performs its usual work even when excerpts are hidden.

Parameters:

- `detail` — `compact` (server default), `links` for citations without excerpts, or `full` for the evidence and routing report
- `query` — required search query
- `provider` — `auto`, `serper`, `serpbase`, `brave`, `tavily`, `querit`, `linkup`, `exa`, `firecrawl`, `parallel`, `you`, `searxng`, `keenable`, `donsetch`, `octen`, `tinyfish`
- `count` — results to return, default `5`, max `20`
- `depth` — fixed to `normal` (Exa deep modes synthesize answers, which the source-only charter excludes)
- `time_range` — `hour`, `day`, `week`, `month`, `year`
- `freshness` — unified `day`, `week`, `month`, or `year` recency request
- `search_type` — `search` or `news` (native on Serper and TinyFish)
- `country` / `language` — explicit locale overrides
- `include_domains` / `exclude_domains` — domain allow/deny lists
- `mode` — `normal` or `research` (research reports progress when the client asks for it)
- `quality_report` — include routing/result diagnostics with `detail: "full"`
- `research_time_budget` — best-effort wall-clock budget for research mode
- `no_cache` — bypass the search cache and fetch live results
- `cache_ttl` — search-cache TTL in seconds (default 3600)

Example MCP arguments:

```json
{
  "query": "latest AI hardware news",
  "provider": "auto",
  "count": 5,
  "quality_report": true,
  "detail": "full"
}
```

### `web_extract`

Parameters:

- `detail` — `compact` (server default) or `full`; overrides env/config
- `urls` — required list of URLs
- `provider` — `auto`, `tavily`, `exa`, `linkup`, `parallel`, `firecrawl`, `you`, `keenable`, `serper`, `donsetch`
- `format` — `markdown` or `html`
- `include_images` — include image metadata when supported
- `include_raw_html` — include raw HTML when supported
- `render_js` — render JavaScript before extraction when supported
- `spans` — select deterministic semantic spans from extracted text
- `spans_query` — optional query used to rank semantic spans

Example MCP arguments:

```json
{
  "urls": ["https://example.com"],
  "provider": "auto",
  "format": "markdown"
}
```

Result shape: `results` holds one entry per requested URL, in request order. Each entry has `url` (where the page was actually fetched, after redirects and normalization), `requested_url` (the URL you passed in, so you can match results to inputs without relying on order), `content`, and `error` when the URL failed. URLs past the per-call limit (default 10) and URLs a provider never reached after a rate-limit, credit or auth error come back as their own entries with `error: "not tried: …"`; pages fetched before such an error are kept. `requested_url` is additive: `url` is unchanged.

## 🧠 Automatic routing examples

With measured ordering and the listed provider configured and enabled:

- `東京 AI ニュース 今日` → Brave multilingual/current search
- `arXiv 2024 LLM scaling laws` → Exa academic discovery
- `CVE-2025 openssl advisory` → Brave security/current search
- `best bookshelf speakers under 1000 EUR Austria` → Brave shopping/local search, with Serper as a later fallback
- `open source alternatives to Linear` → Brave general search
- `recent RAG vs fine-tuning benchmark sources` → source-result discovery; the MCP host may synthesize from returned sources

Guarded providers can still be called explicitly. For a configured provider, `set-auto-allow` is enough to opt into automatic search.

```bash
web-search-plus-mcp config set-auto-allow serpbase on
web-search-plus-mcp config set-auto-allow serpbase off
web-search-plus-mcp config set-auto-allow donsetch on
web-search-plus-mcp config set-auto-allow donsetch off
```

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md) for project boundaries, portable-engine sync rules, provider requirements, security constraints, and pull-request expectations.

Run the same gates as CI:

```bash
python -m pip install --upgrade pip build
python -m pip install -e ".[test]"
python -m pytest tests/ -q -p no:cacheprovider
ruff check --config pyproject.toml .
python -m compileall -q web_search_plus_mcp tests
python scripts/gen_contract_v3_schemas.py --check
python -m build
```

The GitHub Actions workflow runs the test suite on Python 3.10, 3.11, and 3.12, then verifies Ruff, byte-compilation, wheel creation, source-distribution creation, and wheel/sdist parity.

<details>
<summary>Earlier releases and migration notes</summary>

### What's new in 5.1.3

Search and page reading now return compact JSON by default, saving context by removing repeated evidence and execution diagnostics. Source titles, URLs, snippets and bounded page text stay intact. Clients that parse the full v3 contract (including observations and routing receipts) must pass `detail: "full"` or set the server default below. See [docs/RELEASE_5_1_3.md](docs/RELEASE_5_1_3.md).

Google `/goto` source wrappers are dropped without contacting Google by default; classic `/url?q=` links decode locally. Opt in to the bounded resolver with `{"serper": {"resolve_redirects": true}}` in config.json. SerpBase defaults to `device: "mobile"` (configurable as `mobile` or `desktop` under `serpbase`) and prefers canonical URLs. Every search provider shares a conservative corrupt-URL filter. Compact output includes positive `redirects_wrapped`, `redirects_resolved`, `redirects_dropped` and `invalid_urls_dropped` counts; full output retains their complete receipts. DonSeTch 4.10.3 is the tested version.

### Earlier: 5.1.2

5.1.1 was never released, so this covers everything since 5.0.1. No provider request starts after the request deadline, `web_extract` returns exactly one result per requested URL in request order, and each result now carries `requested_url`, the URL you passed in (`url` is where the page was fetched). A rate limit, out-of-credit or auth error partway through a batch keeps the pages already fetched and marks the rest `not tried: …` instead of failing the whole batch, and URLs past the per-call limit of 10 get their own `not tried` row instead of disappearing. The per-request budget no longer depends on SQLite, half-open circuit probes release their lease, and the search cache is keyed by the credentials that produced a result. Brave accepts queries up to its documented 600 characters and 75 words. Hermes-only changes (profile-scoped keys, native backend, `hermes` commands) are not part of this package. See [docs/RELEASE_5_1_2.md](docs/RELEASE_5_1_2.md).

### Earlier: 5.0.1

Bug fixes for 5.0.0: everyday words like "synthesizer" no longer trip the source-only filter, one bad URL no longer sinks a `web_extract` batch (each failed URL gets its own error), empty pages fall back to the next provider, rate-limit waits are capped at 30 s, long queries are shortened for Brave, and auto routing off or a private SearXNG URL no longer break every search. See [docs/RELEASE_5_0_1.md](docs/RELEASE_5_0_1.md).

### Earlier: 5.0.0

Automatic routing picks providers by query type (Brave for most queries including security and shopping, Exa for docs and academic; Serper remains a later fallback), clearly detected query languages reach the provider, research mode fuses provider results, and automatic search falls back faster on errors, empty answers and slow providers. This changes which API quota is used; see [CHANGELOG.md](CHANGELOG.md) for breaking changes.

### Earlier: 4.3.5

Missing-key hints now reach the MCP client, failed calls set `isError: true`, locale settings are applied to Brave, You.com, Firecrawl, SerpBase and SearXNG, dedup keeps `?v=`-style pages apart, and `web_extract` stays within its size limit. See [docs/RELEASE_4_3_5.md](docs/RELEASE_4_3_5.md).

### Earlier: 4.3.4

Missing-key errors point to `web-search-plus-mcp setup`, the `.env` file or the MCP client `env` block instead of an inline key in `config.json`, and DonSeTch no longer loses its stderr excerpt when a session closes. See [docs/RELEASE_4_3_4.md](docs/RELEASE_4_3_4.md).

### Earlier: 4.3.3

`web_extract` converts internationalized hostnames such as `müller.de` to punycode instead of rejecting them. See [docs/RELEASE_4_3_3.md](docs/RELEASE_4_3_3.md).

### Earlier: 4.3.2

Security hardening, matching Hermes Web Search Plus 4.3.2: stricter extract URL validation, same-origin-only redirects, response size limits, no provider error text passed on, option-like domain and URL values refused before any run, and an allowlisted DonSeTch environment. Redirects across host, port or scheme now fail and provider errors are less detailed; see [docs/RELEASE_4_3_2.md](docs/RELEASE_4_3_2.md).

### Earlier: 4.3.1

Faster: searches run inside the MCP server instead of one Python process per call, and provider connections are reused (auto routing 1.70 s → 0.99 s in live tests). Restart the server after adding a key to `.env`. See [4.3.1 notes](docs/RELEASE_4_3_1.md).

### What's new in 4.3.0

Adaptive routing learns again: since the 3.0 engine, provider calls no longer recorded samples. `provider_stats.json` writes are now locked across processes, and `web_search` honours `defaults.max_results` when `count` is omitted. See the [4.3.0 release notes](docs/RELEASE_4_3_0.md).

### What's new in 4.2.1

`web_search` now accepts `no_cache` and `cache_ttl`, matching the CLI. The optional DonSeTch 4.2.9 adapter stays separately installed. See the [4.2.1 release notes](docs/RELEASE_4_2_1.md).

### What's new in 4.2.0

Optional **Jev** is off by default. Enable with `setup --jev --jev-key-file PATH`. Jev can confirm a `news` search type, score extract bodies, and fill language when inference returned none. It is not a search provider. Keep the key in `TYPESAFE_API_KEY_FILE`, never in `config.json`.

Existing MCP tools and setup stay the same. The matching Hermes plugin adds an optional native backend; this MCP package does not include that adapter. The Windows `fcntl` import fix from Hermes [#129](https://github.com/robbyczgw-cla/hermes-web-search-plus/pull/129) is not ported here. See the [4.2.0 release notes](docs/RELEASE_4_2_0.md).

### Earlier: 4.0

Version 4.0.3 tests DonSeTch 3.2.1. Version 4.0.2 adds Parallel Search modes (default `fast`). Version 4.0.1 hardens DonSeTch process reuse and diagnostics. Version 4.0.0 removed the optional Hound provider and added the separately installed DonSeTch 2.1.0 stdio adapter. See the [4.0.0 release notes](docs/RELEASE_4_0_0.md) and [DonSeTch guide](docs/DONSETCH.md) for migration, licensing, and runtime boundaries.

</details>

## Credits

Thanks to [LugMuad](https://github.com/LugMuad) for the native Hermes integration proposal and testing in [#125](https://github.com/robbyczgw-cla/hermes-web-search-plus/issues/125). That opt-in adapter ships in the Hermes plugin, not this MCP package.

Built on the Web Search Plus routing engine and packaged as a standalone MCP server.

## License

MIT © 2026 robbyczgw-cla
