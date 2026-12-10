"""Focused contract tests for unified `doctor` and the fallback/auto_routed contract."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pytest

from web_search_plus_mcp import doctor, providers, readiness, routing, search
from web_search_plus_mcp.compat_v3 import legacy_request_to_v3
from web_search_plus_mcp.config import _deepcopy_default_config
from web_search_plus_mcp.contract_v3 import Capability, ErrorClass
from web_search_plus_mcp.orchestrator_v3 import ProviderPlan
from web_search_plus_mcp.state_store_v3 import CircuitKey, SQLiteStateStore

RESPONSE_SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schemas" / "v3" / "response.schema.json"


def _fake_results(provider_name: str):
    def _impl(query: str, api_key: str, max_results: int = 5, **_kwargs):
        return {
            "provider": provider_name,
            "query": query,
            "results": [
                {
                    "title": f"{provider_name} result",
                    "url": f"https://{provider_name}.example.org/article",
                    "snippet": f"Concrete answer from {provider_name} for {query}.",
                }
            ],
            "images": [],
            "answer": "",
            "metadata": {},
        }

    return _impl


# ---------------------------------------------------------------------------
# 1. Unified `doctor` (Readiness + SQLite circuits + CLI)
# ---------------------------------------------------------------------------


def test_doctor_matches_readiness_states_and_redacts_secrets(tmp_path, monkeypatch, capsys):
    config_path = tmp_path / "config.json"
    state_path = tmp_path / "v3" / "state.sqlite3"
    cfg_data = {
        "version": 1,
        "auto_routing": {
            "disabled_providers": ["tavily"],
            "auto_allow": {"exa": False},
        },
        "v3": {"state_path": str(state_path)},
    }
    config_path.write_text(json.dumps(cfg_data), encoding="utf-8")
    monkeypatch.setenv("WEB_SEARCH_PLUS_CONFIG", str(config_path))
    monkeypatch.setenv("BRAVE_API_KEY", "brave-secret-token-123456")
    monkeypatch.setenv("TAVILY_API_KEY", "tavily-secret-token-123456")
    monkeypatch.setenv("EXA_API_KEY", "exa-secret-token-123456")
    monkeypatch.setenv("LINKUP_API_KEY", "your_linkup_api_key")  # placeholder -> invalid_value

    monkeypatch.setattr(sys, "argv", ["search.py", "doctor", "--json"])
    search.main()
    doctor_out = capsys.readouterr().out

    assert "brave-secret-token-123456" not in doctor_out
    assert "tavily-secret-token-123456" not in doctor_out
    assert "exa-secret-token-123456" not in doctor_out

    doctor_data = json.loads(doctor_out)
    doctor_providers = {item["provider"]: item for item in doctor_data["providers"]}
    readiness_map = readiness.evaluate(cfg_data)

    for name in ("brave", "tavily", "exa", "linkup", "keenable", "you"):
        assert doctor_providers[name]["state"] == readiness_map[name].state.value, name
        assert doctor_providers[name]["configured"] == readiness_map[name].accepted, name
        assert doctor_providers[name]["reason_code"] == readiness_map[name].reason_code, name

    assert doctor_providers["brave"]["state"] == "ready"
    assert doctor_providers["tavily"]["state"] == "disabled"
    assert doctor_providers["tavily"]["disabled"] is True
    assert doctor_providers["exa"]["state"] == "explicit_only"
    assert doctor_providers["exa"]["auto_allowed"] is False
    assert doctor_providers["linkup"]["state"] == "invalid_value"
    assert doctor_providers["linkup"]["error"]["type"] == "config"

    assert doctor_data["ok"] is False
    assert doctor_data["summary"]["search_configured"] is True
    assert doctor_data["summary"]["search_auto_ready"] is True
    assert "linkup" in doctor_data["summary"]["problems"]
    # Side-effect free: running doctor must not create a missing SQLite state DB.
    assert not state_path.exists()
    assert doctor_data["state_store"]["exists"] is False


def test_doctor_reports_active_sqlite_circuits_and_ignores_expired_or_below_threshold(
    tmp_path, monkeypatch, capsys
):
    config_path = tmp_path / "config.json"
    state_path = tmp_path / "v3" / "state.sqlite3"
    config_path.write_text(
        json.dumps({"version": 1, "v3": {"state_path": str(state_path)}}),
        encoding="utf-8",
    )
    monkeypatch.setenv("WEB_SEARCH_PLUS_CONFIG", str(config_path))
    monkeypatch.setenv("BRAVE_API_KEY", "brave-real-key-123456")
    monkeypatch.setenv("SERPER_API_KEY", "serper-real-key-123456")
    monkeypatch.setenv("EXA_API_KEY", "exa-real-key-123456")
    monkeypatch.setenv("KEENABLE_ALLOW_PUBLIC", "1")

    now = int(time.time())
    store = SQLiteStateStore(state_path)
    # Active quota circuit on brave (blocking immediately on 1 failure)
    store.record_failure(
        CircuitKey("brave", Capability.SEARCH, "provider://brave/search", "fp-brave"),
        ErrorClass.QUOTA,
        now=now,
        retry_after_seconds=900,
    )
    # Expired rate-limit circuit on serper (should NOT appear as active)
    store.record_failure(
        CircuitKey("serper", Capability.SEARCH, "provider://serper/search", "fp-serper"),
        ErrorClass.RATE_LIMIT,
        now=now - 120,
        retry_after_seconds=30,
    )
    # Single transient blip on exa (below consecutive-failure threshold of 3 -> still closed)
    store.record_failure(
        CircuitKey("exa", Capability.SEARCH, "provider://exa/search", "fp-exa"),
        ErrorClass.TRANSIENT,
        now=now,
    )

    monkeypatch.setattr(sys, "argv", ["search.py", "doctor", "--json"])
    search.main()
    report = json.loads(capsys.readouterr().out)
    by_provider = {item["provider"]: item for item in report["providers"]}

    assert report["ok"] is True
    assert report["state_store"]["exists"] is True
    assert report["state_store"]["available"] is True
    assert report["state_store"]["active_circuits"] == 1
    assert report["summary"]["open_circuits"] == ["brave"]

    assert by_provider["brave"]["circuit"]["active"] is True
    assert by_provider["brave"]["circuit"]["state"] == "blocked_quota"
    assert by_provider["brave"]["circuit"]["error_class"] == "quota"
    assert by_provider["brave"]["circuit"]["capabilities"] == ["search"]
    assert by_provider["brave"]["circuit"]["remaining_seconds"] > 0
    assert by_provider["brave"]["cooldown"]["active"] is True
    assert by_provider["brave"]["cooldown"]["remaining_seconds"] > 0

    assert by_provider["serper"]["circuit"]["active"] is False
    assert by_provider["serper"]["circuit"]["state"] == "closed"
    assert by_provider["exa"]["circuit"]["active"] is False
    assert by_provider["exa"]["circuit"]["state"] == "closed"
    assert by_provider["keenable"]["state"] == "ready"
    assert by_provider["keenable"]["keyless_public_enabled"] is True

    # Human-readable text output also surfaces the open SQLite circuit cleanly.
    monkeypatch.setattr(sys, "argv", ["search.py", "doctor"])
    search.main()
    text_out = capsys.readouterr().out
    assert "Web Search Plus Doctor" in text_out
    assert "circuit=blocked_quota(quota," in text_out
    assert "open_circuits=1" in text_out
    assert "fp-brave" not in text_out


def test_doctor_live_flag_is_honest_and_runs_local_integrity_check_only(tmp_path, monkeypatch, capsys):
    config_path = tmp_path / "config.json"
    state_path = tmp_path / "v3" / "state.sqlite3"
    SQLiteStateStore(state_path)
    config_path.write_text(
        json.dumps({"version": 1, "v3": {"state_path": str(state_path)}}),
        encoding="utf-8",
    )
    monkeypatch.setenv("WEB_SEARCH_PLUS_CONFIG", str(config_path))
    monkeypatch.setenv("BRAVE_API_KEY", "brave-real-key-123456")

    monkeypatch.setattr(sys, "argv", ["search.py", "doctor", "--live", "--json"])
    search.main()
    report = json.loads(capsys.readouterr().out)

    assert report["mode"] == "offline"
    assert report["live_probes"] == {
        "requested": True,
        "executed": False,
        "reason": "local_only_no_network_probes",
    }
    assert "sqlite_integrity" in report["checks_performed"]
    assert report["state_store"]["integrity"] == "ok"

    monkeypatch.setattr(sys, "argv", ["search.py", "doctor", "--live"])
    search.main()
    text_out = capsys.readouterr().out
    assert "local checks only; live vendor probes not executed" in text_out
    assert "integrity=ok" in text_out


# ---------------------------------------------------------------------------
# 2. Empty-candidate fallback contract (no fabricated "serper")
# ---------------------------------------------------------------------------


def test_route_query_empty_candidates_never_fabricates_serper():
    config = _deepcopy_default_config()
    config["auto_routing"]["fallback_provider"] = "serper"

    decision = routing.route_query("python asyncio documentation", config)

    assert decision["provider"] is None
    assert decision["candidate_order"] == []
    assert decision["reason"] == "no_available_providers"
    assert decision["confidence"] == 0.0
    assert decision["confidence_level"] == "low"


def test_route_query_empty_when_all_configured_providers_are_ineligible(monkeypatch):
    monkeypatch.setenv("BRAVE_API_KEY", "brave-real-key-123456")
    monkeypatch.setenv("EXA_API_KEY", "exa-real-key-123456")
    config = _deepcopy_default_config()
    config["auto_routing"]["disabled_providers"] = ["brave"]
    config["auto_routing"]["auto_allow"] = {"exa": False}
    config["auto_routing"]["fallback_provider"] = "serper"

    decision = routing.route_query("latest security advisories", config)

    assert decision["provider"] is None
    assert decision["candidate_order"] == []
    assert decision["reason"] == "no_available_providers"
    assert decision["auto_allow_excluded"] == ["exa"]


def test_provider_plan_empty_invariant():
    empty_plan = ProviderPlan((), None)
    assert empty_plan.candidate_order == ()
    assert empty_plan.selected_provider is None

    with pytest.raises(ValueError, match="empty provider plan cannot have a selected provider"):
        ProviderPlan((), "serper")


@pytest.mark.parametrize("mode", ["normal", "research"])
def test_planner_and_search_empty_candidates_return_setup_guidance_without_serper(mode):
    jsonschema = pytest.importorskip("jsonschema")
    config = _deepcopy_default_config()
    request = legacy_request_to_v3(
        Capability.SEARCH,
        {"query": "python release notes", "provider": "auto", "mode": mode, "no_cache": True},
    )

    plan = search._plan_search_v3(request, config)
    assert plan.candidate_order == ()
    assert plan.selected_provider is None
    assert plan.routing_metadata["provider"] is None
    assert plan.routing_metadata["reason"] == "no_available_providers"

    v3_response = search.run_search_request_v3(request, config=config)
    v3_dict = v3_response.to_dict()
    assert v3_dict["status"] == "failed"
    assert v3_dict["provider_attempts"] == []
    assert v3_dict["routing_receipt"]["candidate_order"] == []
    assert v3_dict["routing_receipt"]["selected_provider"] is None
    assert v3_dict["error"]["error_class"] == "config"
    assert "provider" not in v3_dict["error"]
    assert "serper" not in v3_dict["error"]["message"].lower()

    schema = json.loads(RESPONSE_SCHEMA_PATH.read_text(encoding="utf-8"))
    jsonschema.validate(v3_dict, schema)

    legacy = search.run_search_request(
        query="python release notes",
        provider="auto",
        mode=mode,
        no_cache=True,
        config=config,
    )
    assert legacy["provider"] is None
    assert legacy["routing"]["provider"] is None
    assert legacy["error_type"] == "provider_setup_required"
    assert legacy["provider_errors"] == []
    assert "serper" not in legacy["error"].lower()
    assert "web-search-plus-mcp setup --preset starter" in legacy["error"]


# ---------------------------------------------------------------------------
# 3. `auto_routed` parity across normal search and research
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "enabled,default_provider,requested_provider,expected_auto_routed",
    [
        (True, None, "auto", True),
        (False, "brave", "auto", False),
        (False, None, "auto", False),
        (True, None, "brave", False),
    ],
    ids=[
        "auto_enabled",
        "auto_disabled_fixed_default",
        "auto_disabled_no_default",
        "explicit_provider",
    ],
)
def test_auto_routed_parity_between_normal_search_and_research(
    monkeypatch,
    enabled,
    default_provider,
    requested_provider,
    expected_auto_routed,
):
    monkeypatch.setenv("BRAVE_API_KEY", "brave-real-key-123456")
    monkeypatch.setenv("EXA_API_KEY", "exa-real-key-123456")
    monkeypatch.setattr(providers, "search_brave", _fake_results("brave"))
    monkeypatch.setattr(providers, "search_exa", _fake_results("exa"))
    monkeypatch.setattr(
        search,
        "extract_plus",
        lambda urls, **_kwargs: {"provider": "exa", "results": [], "routing": {}},
    )

    config = _deepcopy_default_config()
    config["auto_routing"]["enabled"] = enabled
    config["default_provider"] = default_provider

    normal = search.run_search_request(
        query="python asyncio documentation",
        provider=requested_provider,
        mode="normal",
        no_cache=True,
        config=config,
    )
    research = search.run_search_request(
        query="python asyncio documentation",
        provider=requested_provider,
        mode="research",
        no_cache=True,
        config=config,
    )

    assert normal["results"], normal
    assert research["results"], research
    assert normal["routing"]["auto_routed"] is expected_auto_routed
    assert research["routing"]["auto_routed"] is expected_auto_routed
    assert normal["routing"]["auto_routed"] is research["routing"]["auto_routed"]

    # Standalone core CLI path agrees as well.
    args = search.default_search_args(config)
    args.query = "python asyncio documentation"
    args.provider = requested_provider
    args.mode = "normal"
    args.no_cache = True
    core_payload, exit_code = search.execute_search_request(args, config)
    assert exit_code == 0
    assert core_payload["routing"]["auto_routed"] is expected_auto_routed


def test_doctor_module_direct_call_and_formatter_parity(monkeypatch):
    monkeypatch.setenv("BRAVE_API_KEY", "brave-real-key-123456")
    config = _deepcopy_default_config()
    direct = doctor.run_doctor(config)
    via_search = search.run_doctor(config)
    assert direct["ok"] is True
    assert direct["providers"] == via_search["providers"]
    assert doctor.format_doctor_text(direct) == search.format_doctor_text(via_search)
