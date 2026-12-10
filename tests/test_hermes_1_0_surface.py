"""Hermes 1.0 client surface: tool annotations, closed schemas, skill index
description and research ``notifications/progress``."""

import asyncio
import json
import os
from pathlib import Path
import re
import select
import subprocess
import sys
import threading

import pytest
from mcp import Client, MCPError, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import INVALID_PARAMS, TextContent

import web_search_plus_mcp.server as server
from web_search_plus_mcp.config import _deepcopy_default_config
from web_search_plus_mcp.research import research_progress, run_research_mode
from test_research_evidence_stdio import BOOTSTRAP

ROOT = Path(__file__).resolve().parents[1]
SKILL_FILES = sorted(ROOT.glob("**/SKILL.md"))
HERMES_INDEX_DESC_LIMIT = 60


def run(coro):
    return asyncio.run(coro)


# --- tool annotations and closed input schemas --------------------------------

def _wire_tools(mode: str) -> list[dict]:
    async def scenario():
        async with Client(server.app, mode=mode) as client:
            tools = await client.list_tools()
            return [tool.model_dump(by_alias=True, exclude_none=True) for tool in tools.tools]

    return run(scenario())


@pytest.mark.parametrize("mode", ["auto", "legacy"])
def test_both_tools_are_read_only_and_reject_unknown_arguments(mode):
    tools = {tool["name"]: tool for tool in _wire_tools(mode)}
    assert set(tools) == {"web_search", "web_extract"}
    for tool in tools.values():
        annotations = tool["annotations"]
        assert annotations["readOnlyHint"] is True
        assert annotations["destructiveHint"] is False
        assert annotations["idempotentHint"] is True
        assert annotations["openWorldHint"] is True
        assert annotations["title"].startswith("Web Search Plus")
        assert tool["inputSchema"]["additionalProperties"] is False


def test_depth_is_source_only():
    tools = {tool.name: tool for tool in run(server.list_tools())}
    depth = tools["web_search"].input_schema["properties"]["depth"]
    assert depth["enum"] == ["normal"]
    assert depth["default"] == "normal"


@pytest.mark.parametrize(
    ("tool", "arguments", "location"),
    [
        ("web_search", {"query": "x", "qeury": "typo"}, "$"),
        ("web_extract", {"urls": ["https://example.com"], "url": "x"}, "$"),
        ("web_search", {"query": "x", "depth": "deep-reasoning"}, "depth"),
    ],
)
def test_misspelled_or_out_of_charter_arguments_fail_at_the_boundary(monkeypatch, tool, arguments, location):
    async def forbidden(*_args, **_kwargs):
        raise AssertionError("invalid arguments must not reach the engine")

    monkeypatch.setattr(server, "call_tool", forbidden)

    async def scenario():
        async with Client(server.app, mode="auto") as client:
            with pytest.raises(MCPError) as invalid:
                await client.call_tool(tool, arguments)
            return invalid.value

    error = run(scenario())
    assert error.code == INVALID_PARAMS
    assert f"validation failed at {location}" in error.message
    assert "typo" not in error.message


# --- skill index description ---------------------------------------------------

def _skill_description(path: Path) -> str:
    """The frontmatter ``description`` as YAML folds it (plain or ``>-``)."""
    frontmatter = path.read_text(encoding="utf-8").split("---", 2)[1]
    lines = frontmatter.splitlines()
    for index, line in enumerate(lines):
        if not line.startswith("description:"):
            continue
        value = line.split(":", 1)[1].strip()
        if value not in {">", ">-"}:
            return value.strip("'\"")
        folded = []
        for continuation in lines[index + 1:]:
            if continuation and not continuation[0].isspace():
                break
            folded.append(continuation.strip())
        return " ".join(part for part in folded if part)
    raise AssertionError(f"{path} has no description")


def _hermes_index_clip(desc: str, limit: int = HERMES_INDEX_DESC_LIMIT) -> str:
    """Hermes 1.0 skill index clip: word boundary, then an ellipsis."""
    if len(desc) <= limit:
        return desc
    head = desc[:limit - 2]
    boundary = re.search(r"\s\S*$", head)
    if not boundary or boundary.start() == 0:
        return desc[:limit - 3] + "..."
    return re.sub(r"[\s.,;:\-–—(/]+$", "", head[:boundary.start()]) + "..."


def test_skill_files_exist():
    assert ROOT / "skills/web-search-plus/SKILL.md" in SKILL_FILES


@pytest.mark.parametrize("path", SKILL_FILES, ids=lambda path: str(path.relative_to(ROOT)))
def test_skill_description_front_loads_triggers_for_a_60_char_index(path):
    description = _skill_description(path)
    shown = _hermes_index_clip(description)
    first = description[:HERMES_INDEX_DESC_LIMIT]
    for trigger in ("Web Search Plus", "web search", "URL extract", "research"):
        assert trigger in first, (trigger, first)
        assert trigger in shown, (trigger, shown)
    assert shown == "Web Search Plus MCP: web search, URL extract, research..."
    # The rich trigger guidance stays after the front-loaded head.
    for trigger in ("web_search", "web_extract", "wsp", "Serper", "markdown"):
        assert trigger in description


def test_skill_descriptions_stay_in_sync():
    assert len({_skill_description(path) for path in SKILL_FILES}) == 1


# --- research progress in the engine -------------------------------------------

def _payload(provider: str, urls: list[str]) -> dict:
    return {
        "provider": provider,
        "results": [
            {"url": url, "title": f"{provider}-{index}", "description": "result"}
            for index, url in enumerate(urls)
        ],
    }


def _research(**kwargs):
    return run_research_mode(
        query="progress milestones",
        research_providers=["alpha", "beta"],
        execute_search=lambda provider: _payload(
            provider, [f"https://{provider}.example/a", f"https://{provider}.example/b"]
        ),
        extract_urls=lambda urls: {
            "provider": "fixture",
            "results": [{"url": url, "content": "page text"} for url in urls],
        },
        max_results=4,
        max_extract_urls=2,
        time_budget_seconds=None,
        quorum_enabled=False,
        **kwargs,
    )


def test_research_reports_milestones_in_increasing_order():
    events = []
    result = _research(progress_cb=lambda *event: events.append(event))

    totals = {total for _progress, total, _message in events}
    assert totals == {6.0}  # two providers + four pipeline steps
    progress = [value for value, _total, _message in events]
    assert progress == [0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
    messages = [message for _progress, _total, message in events]
    assert messages[0] == "Searching 2 providers"
    assert sum(message.startswith("Provider ") for message in messages) == 2
    assert "Search complete: 4 results from 2/2 providers" in messages
    assert "Extracting 2 sources" in messages
    assert "Extracted 2/2 sources" in messages
    assert messages[-1] == "Finalizing research results"
    assert result["metadata"]["extracted_url_count"] == 2


def test_research_progress_binding_reaches_the_pipeline_and_is_scoped():
    events = []
    with research_progress(lambda *event: events.append(event)):
        _research()
    bound = len(events)
    _research()
    assert bound == 7 and len(events) == bound


def test_progress_callback_errors_never_change_research():
    def broken(*_event):
        raise RuntimeError("client went away")

    expected = _research()
    assert _research(progress_cb=broken) == expected


# --- MCP boundary: token gate and relay ------------------------------------------

def _fake_research_call(seen):
    async def fake_call_tool(name, arguments, *, progress_cb=None):
        seen.append(progress_cb)
        if progress_cb is not None:
            # The engine reports from its worker threads.
            worker = threading.Thread(
                target=lambda: [progress_cb(float(step), 3.0, f"step {step}") for step in range(4)]
            )
            worker.start()
            await asyncio.to_thread(worker.join)
        return [TextContent(type="text", text=json.dumps({"status": "ok", "tool": name}))]

    return fake_call_tool


def test_progress_only_when_the_client_sent_a_token(monkeypatch):
    # Legacy era over the in-memory JSON-RPC pipe: a progress callback puts
    # _meta.progressToken on the request. (The modern in-memory dispatcher
    # sends no token at all, so the server stays silent there by design.)
    mode = "legacy"
    seen = []
    monkeypatch.setattr(server, "call_tool", _fake_research_call(seen))
    arguments = {"query": "q", "mode": "research"}

    async def scenario():
        received = []

        async def on_progress(progress, total, message):
            received.append((progress, total, message))

        async with Client(server.app, mode=mode) as client:
            with_token = await client.call_tool("web_search", arguments, progress_callback=on_progress)
            without_token = await client.call_tool("web_search", arguments)
            normal_with_token = await client.call_tool(
                "web_search", {"query": "q"}, progress_callback=on_progress
            )
        return received, (with_token, without_token, normal_with_token)

    received, results = run(scenario())
    assert all(result.is_error is False for result in results)
    assert received == [(float(step), 3.0, f"step {step}") for step in range(4)]
    assert seen[0] is not None
    # No token, or not research: the engine gets no progress callback at all.
    assert seen[1:] == [None, None]


def test_modern_in_memory_client_without_token_gets_no_progress(monkeypatch):
    seen = []
    monkeypatch.setattr(server, "call_tool", _fake_research_call(seen))

    async def scenario():
        received = []

        async def on_progress(progress, total, message):
            received.append(progress)

        async with Client(server.app, mode="auto") as client:
            assert client.protocol_version == "2026-07-28"
            await client.call_tool("web_search", {"query": "q", "mode": "research"}, progress_callback=on_progress)
        return received

    assert run(scenario()) == []
    assert seen == [None]


def test_progress_send_failures_never_fail_the_tool_call(monkeypatch):
    seen = []
    monkeypatch.setattr(server, "call_tool", _fake_research_call(seen))

    class BrokenSession:
        async def report_progress(self, *_args, **_kwargs):
            raise ConnectionError("peer gone")

    class Ctx:
        session = BrokenSession()
        request_id = 7
        meta = {"progress_token": "t"}

    params = server.CallToolRequestParams(name="web_search", arguments={"query": "q", "mode": "research"})
    result = run(server._mcp_call_tool(Ctx(), params))
    assert result.is_error is False
    assert seen[0] is not None


@pytest.mark.parametrize("token", [True, None, 1.5])
def test_malformed_tokens_are_ignored(token):
    class Ctx:
        meta = {"progress_token": token}

    params = server.CallToolRequestParams(name="web_search", arguments={})
    assert server._progress_token(Ctx(), params) is None


# --- real stdio server, real research pipeline; only provider HTTP is faked ----

def _stdio_env(tmp_path):
    config = _deepcopy_default_config()
    config["auto_routing"].update({"provider_priority": ["tavily"],
                                   "extract_provider_priority": ["tavily"],
                                   "auto_allow": {"tavily": True}})
    config["quality"].update({"filter_spam": False, "max_results_per_domain": 0})
    config["bounded_context"].update({"cache_root": str(tmp_path / "text")})
    config["v3"] = {"state_path": str(tmp_path / "state.sqlite3"),
                    "cache_dir": str(tmp_path / "cache")}
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(config))
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path),
           "PYTHONPATH": str(ROOT),
           "WEB_SEARCH_PLUS_CONFIG": str(config_path), "TAVILY_API_KEY": "fixture-only",
           "WSP_CACHE_DIR": str(tmp_path / "cache"),
           "HTTP_TRACE": str(tmp_path / "http-trace"), "EVIDENCE_SCENARIO": "success"}
    return env


def _start_stdio_server(tmp_path):
    env = _stdio_env(tmp_path)
    return subprocess.Popen([sys.executable, "-c", BOOTSTRAP],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, encoding="utf-8", env=env, cwd=tmp_path)


def _exchange(proc, message):
    """Send one message; for requests, return (notifications, response)."""
    proc.stdin.write(json.dumps(message) + "\n")
    proc.stdin.flush()
    if "id" not in message:
        return [], None
    notifications = []
    while True:
        assert select.select([proc.stdout], [], [], 25)[0], "MCP response timed out"
        line = json.loads(proc.stdout.readline())
        if line.get("id") == message["id"] and "method" not in line:
            return notifications, line
        notifications.append(line)


def _research_call(request_id, *, token=None, mode="research"):
    params = {"name": "web_search", "arguments": {
        "query": "page evidence", "provider": "tavily", "mode": mode, "count": 5,
        "research_time_budget": 10, "no_cache": True}}
    if token is not None:
        params["_meta"] = {"progressToken": token}
    return {"jsonrpc": "2.0", "id": request_id, "method": "tools/call", "params": params}


def test_stdio_research_emits_progress_only_with_a_token(tmp_path):
    proc = _start_stdio_server(tmp_path)
    try:
        _exchange(proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "hermes-1.0-progress-test", "version": "1"}}})
        _exchange(proc, {"jsonrpc": "2.0", "method": "notifications/initialized"})

        _, listed = _exchange(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        for tool in listed["result"]["tools"]:
            assert tool["annotations"]["readOnlyHint"] is True
            assert tool["inputSchema"]["additionalProperties"] is False

        with_token, response = _exchange(proc, _research_call(3, token="wsp-progress-3"))
        assert not response["result"].get("isError"), response
        progress = [n for n in with_token if n.get("method") == "notifications/progress"]
        assert progress, with_token
        assert {n["params"]["progressToken"] for n in progress} == {"wsp-progress-3"}
        values = [n["params"]["progress"] for n in progress]
        assert values == sorted(set(values))
        assert values[-1] == progress[-1]["params"]["total"]
        messages = [n["params"]["message"] for n in progress]
        assert messages[0].startswith("Searching ")
        assert any(m.startswith("Search complete") for m in messages)
        assert any(m.startswith("Extracting ") for m in messages)
        assert messages[-1] == "Finalizing research results"

        # No token: silent. Normal mode with a token: silent as well. Stray
        # progress for the finished call would also show up here.
        without_token, response = _exchange(proc, _research_call(4))
        assert not response["result"].get("isError"), response
        normal, response = _exchange(proc, _research_call(5, token="wsp-progress-5", mode="normal"))
        assert not response["result"].get("isError"), response
        assert [n for n in without_token + normal if n.get("method") == "notifications/progress"] == []
    finally:
        proc.kill()
        proc.wait(10)
        proc.stdin.close()
        proc.stdout.close()
        proc.stderr.close()


@pytest.mark.parametrize("mode", ["auto", "legacy"])
def test_sdk_client_over_stdio_gets_research_progress_in_both_eras(tmp_path, mode):
    """What Hermes does: the SDK client passes a progress callback over stdio."""
    parameters = StdioServerParameters(
        command=sys.executable, args=["-c", BOOTSTRAP], env=_stdio_env(tmp_path), cwd=str(tmp_path),
    )
    arguments = {"query": "page evidence", "provider": "tavily", "mode": "research",
                 "count": 5, "research_time_budget": 10, "no_cache": True}

    async def scenario():
        received = []

        async def on_progress(progress, total, message):
            received.append((progress, total, message))

        async with Client(stdio_client(parameters), mode=mode, read_timeout_seconds=30) as client:
            first = await client.call_tool("web_search", arguments, progress_callback=on_progress)
            with_callback = list(received)
            second = await client.call_tool("web_search", arguments)
            protocol = client.protocol_version
        return protocol, first, second, with_callback, received

    protocol, first, second, with_callback, received = run(scenario())
    assert protocol == {"auto": "2026-07-28", "legacy": "2025-11-25"}[mode]
    assert first.is_error is False and second.is_error is False
    assert with_callback, "research progress must reach the SDK client"
    assert [message for _p, _t, message in with_callback][-1] == "Finalizing research results"
    assert received == with_callback  # nothing for the call without a callback
