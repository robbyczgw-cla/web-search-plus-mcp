# Web Search Plus MCP 6.0.0

Use the new links view on `web_search` to collect citations without snippets or page excerpts.

```json
{"query":"Python asyncio TaskGroup official documentation","count":3,"detail":"links"}
```

The response keeps titles, URLs, available dates, cache status and warnings. Omit `detail` to use your server default. Changing the view can reuse a cached result. Research still performs its usual work when excerpts are hidden.

## Search behavior

- When several callers submit the same normal search in one process, they can share one cache fill. Each caller gets its own execution ID. A failed, empty or slow search can still lead to another request. Explicit cache bypass and research calls stay independent.
- Documentation searches can move the named project's reference pages ahead of blogs, including when a provider is pinned. Ranking uses domain and path signals. Check the source before relying on its contents.
- With a short wall-clock budget, automatic search can start a second provider earlier. This can incur another charge. Explicit hedge delays and request limits still apply.
- Search result processing and cache hits use less local CPU time in our offline benchmarks. Network and provider latency still account for most of a typical live search.

## Upgrading from 5.2.0

Existing provider keys and settings can stay in place. The v3 contract and SQLite schema are unchanged. Cache identity now includes more provider, locale and filtering settings. Expect a cold first request after upgrading. No manual cache deletion is needed.

Change the package pin in your client to `web-search-plus-mcp==6.0.0` and restart the MCP server so the client discovers its updated tool schema. Verify the package from a shell with `uvx --from web-search-plus-mcp==6.0.0 web-search-plus-mcp status --json`.

The server default remains `compact`. Environment and config defaults still accept only `compact` and `full`. Use `links` on individual search calls. Extraction is unchanged. Clients that parse v3 evidence or quality reports should keep requesting `detail="full"`.
