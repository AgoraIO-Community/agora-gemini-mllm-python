"""Gemini agent wiring and lifecycle tests against a mocked v3 Platform API (no cloud requests)."""
import asyncio
import json
import sys

import httpx

import pytest


def _fresh_agent_module():
    sys.modules.pop("agent", None)
    import agent
    return agent


@pytest.mark.parametrize("missing", ["AGORA_APP_ID", "AGORA_APP_CERTIFICATE", "GOOGLE_API_KEY"])
def test_agent_requires_env(fake_env, monkeypatch, missing):
    monkeypatch.delenv(missing, raising=False)
    agent = _fresh_agent_module()
    with pytest.raises(ValueError):
        agent.Agent()


def test_agent_constructs_with_full_env(fake_env):
    agent = _fresh_agent_module()
    instance = agent.Agent()
    assert instance.app_id == fake_env["AGORA_APP_ID"]
    assert instance.client is not None


APP_ID = "0123456789abcdef0123456789abcdef"
EPHEMERAL_URL = f"https://agents.api.agora.io/v1/projects/{APP_ID}/sessions/ephemeral"
TRANSCRIBE = {"transcribe_agent": True, "transcribe_user": True}
# Same persona text as the Next.js and Go recipes.
GREETING = "Hi there! I'm Ada, your virtual assistant from Agora. How can I help?"
PROMPT = (
    "You are Ada, an agentic developer advocate from Agora. You help developers understand and build with "
    "Agora's Conversational AI platform.\n\n"
    "Agora is a real-time communications company. The product you represent is the Agora Conversational AI Engine.\n\n"
    "If you do not know a specific fact about Agora, say so plainly and suggest checking docs.agora.io. "
    "Keep most replies to one or two sentences unless the user explicitly asks for more detail."
)


def _mock_platform(monkeypatch, stop_status=200, stop_body=None):
    """Answer the SDK's v3 Platform API requests; record (method, url, headers, body)."""
    requests = []

    async def send(self, request, **kwargs):
        requests.append((request.method, str(request.url), dict(request.headers), json.loads(request.content or "{}")))
        if str(request.url).endswith(":stop"):
            body = stop_body if stop_body is not None else {
                "agent_session_id": "session-id", "status": "stopping", "create_ts": 1, "stop_ts": None, "failure": None
            }
            return httpx.Response(stop_status, json=body, request=request)
        return httpx.Response(200, json={"agent_session_id": "session-id", "create_ts": 1, "status": "running"}, request=request)

    monkeypatch.setattr(httpx.AsyncClient, "send", send)
    return requests


def _start(monkeypatch, agent_module, **start_kwargs):
    """Start through the real SDK session; return (result, method, url, headers, body)."""
    requests = _mock_platform(monkeypatch)
    kwargs = {"channel_name": "ch", "agent_uid": 1, "user_uid": 2, **start_kwargs}
    result = asyncio.run(agent_module.Agent().start(**kwargs))
    assert len(requests) == 1
    return (result, *requests[0])


@pytest.mark.parametrize(
    "model,extra,feature,params",
    [
        ("models/gemini-live-1", {}, "gemini", {"voice": "Puck", **TRANSCRIBE}),
        ("models/gemini-live-1", {"thinking_level": "low"}, "gemini", {"voice": "Puck", "thinking_level": "low", **TRANSCRIBE}),
        ("gemini-4-live", {}, "gemini", {"voice": "Puck", **TRANSCRIBE}),
        ("gemini-4-live", {"thinking_level": "medium"}, "gemini", {"voice": "Puck", "thinking_level": "medium", **TRANSCRIBE}),
        ("models/gemini-3.8-live", {}, None, {"voice": "Puck", **TRANSCRIBE}),
        (
            "models/gemini-3.8-live-extended-thinking",
            {"thinking_level": "high"},
            None,
            {"voice": "Puck", "thinking_level": "high", **TRANSCRIBE},
        ),
    ],
)
def test_gemini_live_start_body(fake_env, monkeypatch, model, extra, feature, params):
    agent = _fresh_agent_module()
    result, method, url, headers, body = _start(monkeypatch, agent, model=model, **extra)
    assert result == {"agent_id": "session-id", "channel_name": "ch", "status": "started"}
    # Every model starts an ephemeral v3 session; the SDK adds the gemini
    # feature header for the early access models only.
    assert (method, url) == ("POST", EPHEMERAL_URL)
    assert headers.get("agora-feature") == feature

    assert sorted(body) == ["agent", "lifecycle", "transport"]
    config = body["agent"]
    assert {"advanced_features", "parameters"}.isdisjoint(config)
    assert config["instructions"] == PROMPT
    assert config["greeting"] == {"mode": "text", "text": GREETING}
    pipeline = config["pipeline"]
    assert pipeline["mode"] == "realtime"
    assert {"asr", "llm", "tts", "turn_detection"}.isdisjoint(pipeline)
    mllm = pipeline["mllm"]
    assert mllm["vendor"] == "gemini"
    assert mllm["model"] == model
    assert mllm["credential"] == {"mode": "byok", "fields": {"api_key": fake_env["GOOGLE_API_KEY"]}}
    assert mllm["params"] == params
    for absent in ("api_key", "greeting_message", "enable"):
        assert absent not in mllm

    assert body["transport"]["type"] == "rtc"
    assert body["transport"]["channel"] == "ch"
    assert body["transport"]["uid"] == "1"
    assert body["transport"]["subscribe_uids"] == ["2"]
    assert body["transport"]["token"]
    assert body["transport"]["audio_scenario"] == "chorus"
    assert body["lifecycle"] == {"max_duration_ms": 3_600_000}


@pytest.mark.parametrize("level", [None, "low", "medium", "high"])
def test_duplex_start_body(fake_env, monkeypatch, level):
    # Gemini Live Duplex 1: English only, server VAD only, no history or text input, prebuilt voices only.
    agent = _fresh_agent_module()
    extra = {} if level is None else {"thinking_level": level}
    _, method, url, headers, body = _start(monkeypatch, agent, model="models/gemini-live-duplex-1", **extra)
    assert (method, url) == ("POST", EPHEMERAL_URL)
    assert headers["agora-feature"] == "gemini"
    config = body["agent"]
    assert config["instructions"] == PROMPT
    assert config["greeting"] == {"mode": "text", "text": GREETING}
    pipeline = config["pipeline"]
    assert pipeline["mode"] == "realtime"
    assert pipeline["turn_detection"] == {"type": "server_vad"}
    mllm = pipeline["mllm"]
    assert mllm["vendor"] == "gemini_duplex"
    assert mllm["model"] == "models/gemini-live-duplex-1"
    assert mllm["url"] == "wss://generativelanguage.googleapis.com/v1beta/interactions/live"
    assert mllm["credential"] == {"mode": "byok", "fields": {"api_key": fake_env["GOOGLE_API_KEY"]}}
    assert mllm.get("params", {}) == ({} if level is None else {"thinking_level": level})


def test_default_model_is_gemini_live_duplex_1(fake_env, monkeypatch):
    agent = _fresh_agent_module()
    _, _, _, _, body = _start(monkeypatch, agent)
    assert body["agent"]["pipeline"]["mllm"]["vendor"] == "gemini_duplex"
    assert body["agent"]["pipeline"]["mllm"]["model"] == "models/gemini-live-duplex-1"


@pytest.mark.parametrize("bad", ["", "none", "minimal", "HIGH", "max"])
def test_gemini_4_live_rejects_unknown_thinking_level(fake_env, bad):
    agent = _fresh_agent_module()
    with pytest.raises(ValueError, match="thinking_level"):
        asyncio.run(agent.Agent().start(channel_name="c", agent_uid=1, user_uid=2, model="gemini-4-live", thinking_level=bad))


def test_thinking_levels_match_sdk():
    from agora_agent.agentkit.vendors.mllm import GEMINI_THINKING_LEVELS
    agent = _fresh_agent_module()
    assert agent.THINKING_LEVELS == frozenset(GEMINI_THINKING_LEVELS)
    assert agent.DEFAULT_MODEL == "models/gemini-live-duplex-1"
    assert agent.DEMO_MODELS[:2] == ("models/gemini-live-duplex-1", "models/gemini-live-1")
    assert set(agent.DEMO_MODELS) == {
        "models/gemini-live-1",
        "models/gemini-live-duplex-1",
        "gemini-4-live",
        "models/gemini-3.8-live",
        "models/gemini-3.8-live-extended-thinking",
    }
    assert "gemini-4-live-translate" not in agent.DEMO_MODELS


def test_thinking_level_rejected_for_plain_38(fake_env):
    agent = _fresh_agent_module()
    with pytest.raises(ValueError, match="thinking level is not supported by models/gemini-3.8-live"):
        asyncio.run(agent.Agent().start(
            channel_name="c", agent_uid=1, user_uid=2, model="models/gemini-3.8-live", thinking_level="low"
        ))


def test_start_validates_arguments(fake_env):
    agent = _fresh_agent_module()
    instance = agent.Agent()
    with pytest.raises(ValueError):
        asyncio.run(instance.start(channel_name="", agent_uid=1, user_uid=2))
    with pytest.raises(ValueError):
        asyncio.run(instance.start(channel_name="c", agent_uid=0, user_uid=2))
    # Unknown models and the translate model are rejected, and the message lists the supported ones.
    for bad in ("unknown", "not-a-real-model", "gemini-4-live-translate"):
        with pytest.raises(ValueError, match="Invalid model") as exc:
            asyncio.run(instance.start(channel_name="c", agent_uid=1, user_uid=2, model=bad))
        assert "gemini-4-live" in str(exc.value) and "models/gemini-3.8-live" in str(exc.value)


@pytest.mark.parametrize(
    "kwargs,match",
    [
        ({"channel_name": "x" * 65}, "channel_name"),
        ({"channel_name": "é" * 33}, "channel_name"),
        ({"agent_uid": 2**31}, "at most"),
        ({"user_uid": 2**31}, "at most"),
    ],
)
def test_start_enforces_v3_limits(fake_env, monkeypatch, kwargs, match):
    agent = _fresh_agent_module()
    requests = _mock_platform(monkeypatch)
    with pytest.raises(ValueError, match=match):
        asyncio.run(agent.Agent().start(**{"channel_name": "c", "agent_uid": 1, "user_uid": 2, **kwargs}))
    assert requests == []


def test_recipe_sets_no_hosts_or_headers():
    import inspect
    agent = _fresh_agent_module()
    source = inspect.getsource(agent)
    for absent in ("agora-feature\"", "Area", "preview", "create_preview_session_clients", "url="):
        assert absent not in source


def test_stop_uses_active_session(fake_env, monkeypatch):
    agent = _fresh_agent_module()
    requests = _mock_platform(monkeypatch)
    instance = agent.Agent()
    asyncio.run(instance.start(channel_name="ch", agent_uid=1, user_uid=2))
    asyncio.run(instance.stop("session-id"))
    method, url, headers, _ = requests[-1]
    assert (method, url) == ("POST", f"https://agents.api.agora.io/v1/projects/{APP_ID}/sessions/session-id:stop")
    assert instance._sessions == {}


def test_stop_unknown_id_uses_client_stop(fake_env, monkeypatch):
    agent = _fresh_agent_module()
    requests = _mock_platform(monkeypatch)
    asyncio.run(agent.Agent().stop("other-id"))
    assert [(m, u) for m, u, _, _ in requests] == [
        ("POST", f"https://agents.api.agora.io/v1/projects/{APP_ID}/sessions/other-id:stop")
    ]


@pytest.mark.parametrize(
    "status,body",
    [
        (409, {"reason": "TaskNotRunning", "message": "agent is not running"}),
        (404, {"reason": "TaskNotFound", "message": "not found"}),
    ],
)
def test_stop_treats_already_stopped_as_success(fake_env, monkeypatch, status, body):
    agent = _fresh_agent_module()
    _mock_platform(monkeypatch, stop_status=status, stop_body=body)
    asyncio.run(agent.Agent().stop("gone-id"))


def test_stop_failure_keeps_session_for_retry(fake_env, monkeypatch):
    agent = _fresh_agent_module()
    _mock_platform(monkeypatch)
    instance = agent.Agent()
    asyncio.run(instance.start(channel_name="ch", agent_uid=1, user_uid=2))
    _mock_platform(monkeypatch, stop_status=500, stop_body={"reason": "Internal", "message": "boom"})
    with pytest.raises(Exception):
        asyncio.run(instance.stop("session-id"))
    assert "session-id" in instance._sessions
