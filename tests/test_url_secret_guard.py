import asyncio
import json

import pytest

from web_search_plus_mcp import server
from web_search_plus_mcp.extract import extract_plus
from web_search_plus_mcp.urls import url_carries_secret


@pytest.mark.parametrize("value", [
    "sk-proj-Abc123def456", "ghp_Abc123def456", "BSAAbc123def456",
    "tvly-Abc123def456", "fc-Abc123def456", "fc-a1b2c3d4e5f67890abcd",
    "fc-bayern-munich-transfer", "pplx-Abc123def456",
    "gsk_Abc123def456", "hf_Abc123def456", "xoxb-Abc123def456",
    "AKIA1234567890ABCDEF", "ASIA1234567890ABCDEF",
    "AIza" + "a" * 30, "sk_live_Abc123def456", "rk_live_Abc123def456",
    "eyJabc.eyJdef.signature", "%2573%256b-proj-Abc123def456",
])
def test_secret_prefixes(value):
    assert url_carries_secret("https://example.com/?key=" + value)


def test_real_firecrawl_key_in_path_is_blocked():
    assert url_carries_secret("https://example.com/fc-a1b2c3d4e5f67890abcd")


@pytest.mark.parametrize("url", [
    "https://example.com/sk-hynix-to-build-new-fab",
    "https://example.com/sk-telecom-news.html",
    "https://example.com/docs?key=public",
    "https://datatracker.ietf.org/doc/html/rfc-9110-http-semantics",
    "https://example.com/ABSA_1234567890",
    "https://example.com/news/fc-bayern-munich-transfer",
])
def test_public_urls(url):
    assert not url_carries_secret(url)


def test_userinfo_and_held_secret():
    assert url_carries_secret("https://user:password@example.com/")
    assert url_carries_secret("https://example.com/?q=custom%2Dsecret", ["custom-secret"])


def test_extract_refuses_before_execution(monkeypatch):
    monkeypatch.setattr("web_search_plus_mcp.extract.execute_v3_request", lambda *a, **k: pytest.fail("executed"))
    secret = "custom-secret-value"
    result = extract_plus(["https://example.com/?key=" + secret], config={"brave": {"api_key": secret}})
    assert result["error"].startswith("Extraction URL blocked")
    assert secret not in str(result)


def test_donsetch_bin_is_not_treated_as_secret(monkeypatch):
    from web_search_plus_mcp.extract import _guard_extract_secrets

    monkeypatch.setenv("DONSETCH_BIN", "/usr/local/bin/donsetch")
    _guard_extract_secrets(
        [
            "https://example.com/docs/donsetch",
            "https://example.com/usr/local/bin/donsetch",
        ],
        {},
    )
    monkeypatch.setenv("DONSETCH_BIN", "donsetch")
    _guard_extract_secrets(["https://example.com/docs/donsetch"], {})


@pytest.mark.parametrize("detail", ["compact", "full"])
def test_mcp_web_extract_blocks_secret_url_before_dispatch(monkeypatch, detail):
    async def forbidden(*_args, **_kwargs):
        pytest.fail("secret URL must not reach _run_cmd or HTTP")

    monkeypatch.setattr(server, "_run_cmd", forbidden)
    secret = "sk-proj-1234567890abcdef"
    content = asyncio.run(
        server.call_tool(
            "web_extract",
            {"urls": [f"https://example.com/?key={secret}"], "detail": detail},
        )
    )
    raw = content[0].text
    payload = json.loads(raw)
    assert payload["status"] == "failed"
    assert payload["results"] == []
    assert payload["error"].startswith("Extraction URL blocked")
    assert secret not in raw
    if detail == "full":
        assert payload["error_v3"]["error_class"] == "invalid_request"


@pytest.mark.inprocess
def test_mcp_web_extract_blocks_held_env_secret_without_http(monkeypatch):
    monkeypatch.setattr(
        "web_search_plus_mcp.extract.execute_v3_request",
        lambda *a, **k: pytest.fail("executed"),
    )
    secret = "custom-held-token-987654"
    monkeypatch.setenv("BRAVE_API_KEY", secret)
    content = asyncio.run(
        server.call_tool(
            "web_extract",
            {"urls": [f"https://example.com/?q={secret}"]},
        )
    )
    raw = content[0].text
    payload = json.loads(raw)
    assert payload["status"] == "failed"
    assert payload["error"].startswith("Extraction URL blocked")
    assert secret not in raw
