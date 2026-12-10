# web-search-plus-mcp 5.2.0

Released 2026-12-10. Synced with Hermes Plugin 5.2.0 engine improvements and ready for Hermes 1.0 MCP clients.

## Added

- **Read-only MCP tool annotations (Hermes 1.0 ready).** `web_search` and `web_extract` declare `ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)` so clients such as Hermes 1.0 apply read-only approval semantics and allow `SAFE_READ_ONLY` retries after reconnects.
- **Live research progress notifications.** `web_search` with `mode="research"` emits MCP `notifications/progress` milestones as providers complete, search finishes, sources are extracted, and results are finalized. Progress is sent only when the client supplies `_meta.progressToken`, and callback or transport failures never alter the result.
- **Secret-in-URL exfiltration guard on `web_extract`.** Both the MCP boundary and the extraction engine reject URLs carrying embedded credentials, sensitive secret query parameters, or token patterns before any provider request is dispatched.

## Changed

- **Closed tool schemas and source-only `depth` parity.** Both tool input schemas enforce `additionalProperties: false` so unknown or misspelled arguments fail with `INVALID_PARAMS`, `depth` is narrowed to `["normal"]` to match the source-only engine, and `glama.json` is synced with the live schema.
- **60-character skill index description.** `skills/web-search-plus/SKILL.md` front-loads its trigger description within 60 characters (`skills.index_desc_limit: 60`).

## Fixed

- **Unified `doctor` on readiness and read-only SQLite circuits.** `doctor` now shares the readiness engine with `status` and reads active SQLite circuit-breaker rows without mutating or creating state. Passing `--live` runs local SQLite integrity checks (`PRAGMA quick_check`) and explicitly reports that live vendor network probes are not executed.
- **Unified empty-candidate fallback and `auto_routed` contract.** When no search provider is configured or eligible, routing and planning return an explicit empty candidate pool (`provider: null`, `reason: "no_available_providers"`) with actionable setup guidance instead of fabricating an unconfigured `serper` fallback. `routing.auto_routed` now resolves identically across normal search, research mode, and standalone CLI runs.

## Checked before release

- Full pytest suite green (including Hermes 1.0 surface, URL secret guard, unified doctor, and empty-candidate/auto-routing contract tests).
- `ruff==0.15.12 check .` clean with zero errors.
- Clean sdist and wheel build verified in an isolated virtual environment (`web-search-plus-mcp --version` reports `5.2.0`).
