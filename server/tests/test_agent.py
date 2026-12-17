"""Gemini preview agent wiring and lifecycle tests (no cloud requests)."""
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


def _capture_start(monkeypatch, agent_module, **start_kwargs):
    """Run Agent.start with a fake session and return the resolved mllm dict + agent kwargs."""
    captured = {}

    class FakeSession:
        async def start(self):
            return "test-agent-id"

        async def stop(self):
            captured["stopped"] = True

    def fake_create_async_session(self, **kwargs):
        captured["mllm"] = self._mllm
        captured["greeting"] = self._greeting
        captured["channel"] = kwargs.get("channel")
        captured["remote_uids"] = kwargs.get("remote_uids")
        return FakeSession()

    from agora_agent.agentkit import Agent as AgoraAgent
    monkeypatch.setattr(AgoraAgent, "create_async_session", fake_create_async_session)
    instance = agent_module.Agent()
    result = asyncio.run(instance.start(**start_kwargs))
    return instance, result, captured


def test_start_wires_gemini_4_live_and_returns_shape(fake_env, monkeypatch):
    agent = _fresh_agent_module()
    instance, result, captured = _capture_start(
        monkeypatch, agent, channel_name="ch", agent_uid=111, user_uid=222, model="gemini-4-live"
    )
    assert result == {"agent_id": "test-agent-id", "channel_name": "ch", "status": "started"}
    mllm = captured["mllm"]
    assert mllm["vendor"] == "gemini"
    assert mllm["params"]["model"] == "gemini-4-live"
    assert mllm["params"]["voice"] == "Puck"
    assert mllm["params"]["instructions"] == agent.AGENT_INSTRUCTIONS
    assert mllm["api_key"] == fake_env["GOOGLE_API_KEY"]
    assert "api_key" not in mllm["params"]
    assert mllm["greeting_message"] == agent.AGENT_GREETING
    assert "greeting" not in mllm
    assert "thinking_level" not in mllm["params"]
    assert captured["channel"] == "ch"
    assert captured["remote_uids"] == ["222"]


def test_default_model_is_gemini_live_duplex_1(fake_env, monkeypatch):
    agent = _fresh_agent_module()
    _, _, captured = _capture_start(monkeypatch, agent, channel_name="ch", agent_uid=1, user_uid=2)
    assert captured["mllm"]["vendor"] == "gemini_duplex"
    assert captured["mllm"]["params"]["model"] == "models/gemini-live-duplex-1"
    assert "thinking_level" not in captured["mllm"]["params"]


def test_gemini_live_1_uses_gemini_vendor(fake_env, monkeypatch):
    agent = _fresh_agent_module()
    _, _, captured = _capture_start(
        monkeypatch, agent, channel_name="ch", agent_uid=1, user_uid=2, model="models/gemini-live-1"
    )
    assert captured["mllm"]["vendor"] == "gemini"
    assert captured["mllm"]["params"]["model"] == "models/gemini-live-1"


@pytest.mark.parametrize("model", ["models/gemini-live-1", "models/gemini-live-duplex-1"])
@pytest.mark.parametrize("level", ["low", "medium", "high"])
def test_new_models_send_thinking_level(fake_env, monkeypatch, model, level):
    agent = _fresh_agent_module()
    _, _, captured = _capture_start(
        monkeypatch, agent, channel_name="ch", agent_uid=1, user_uid=2, model=model, thinking_level=level
    )
    assert captured["mllm"]["params"]["model"] == model
    assert captured["mllm"]["params"]["thinking_level"] == level


def test_duplex_uses_gemini_live_duplex_with_minimal_options(fake_env, monkeypatch):
    # Gemini Live Duplex 1: English only, server VAD only, no history or text input, prebuilt voices only.
    agent = _fresh_agent_module()
    _, _, captured = _capture_start(
        monkeypatch, agent, channel_name="ch", agent_uid=1, user_uid=2, model="models/gemini-live-duplex-1"
    )
    mllm = captured["mllm"]
    assert mllm["vendor"] == "gemini_duplex"
    assert mllm["url"] == "wss://generativelanguage.googleapis.com/v1beta/interactions/live"
    assert mllm["turn_detection"] == {"mode": "server_vad"}
    assert mllm["params"]["model"] == "models/gemini-live-duplex-1"
    for absent in ("voice", "language", "google_search", "transcribe_agent", "transcribe_user", "language_codes", "messages", "input_modalities"):
        assert absent not in mllm["params"] and absent not in mllm


@pytest.mark.parametrize("level", ["low", "medium", "high"])
def test_gemini_4_live_sends_thinking_level(fake_env, monkeypatch, level):
    agent = _fresh_agent_module()
    _, _, captured = _capture_start(
        monkeypatch, agent, channel_name="ch", agent_uid=1, user_uid=2, model="gemini-4-live", thinking_level=level
    )
    assert captured["mllm"]["params"]["model"] == "gemini-4-live"
    assert captured["mllm"]["params"]["thinking_level"] == level
    assert captured["mllm"]["params"]["instructions"] == agent.AGENT_INSTRUCTIONS
    assert captured["mllm"]["greeting_message"] == agent.AGENT_GREETING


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


@pytest.mark.parametrize("model", ["models/gemini-3.8-live", "models/gemini-3.8-live-extended-thinking"])
def test_gemini_38_models_are_accepted_and_build_the_sdk_model(fake_env, monkeypatch, model):
    agent = _fresh_agent_module()
    _, result, captured = _capture_start(
        monkeypatch, agent, channel_name="ch", agent_uid=1, user_uid=2, model=model
    )
    assert result["status"] == "started"
    mllm = captured["mllm"]
    assert mllm["vendor"] == "gemini"
    assert mllm["params"]["model"] == model
    assert mllm["params"]["instructions"] == agent.AGENT_INSTRUCTIONS
    assert mllm["greeting_message"] == agent.AGENT_GREETING
    assert "thinking_level" not in mllm["params"]


def test_thinking_level_accepted_for_38_extended_thinking(fake_env, monkeypatch):
    agent = _fresh_agent_module()
    _, _, captured = _capture_start(
        monkeypatch, agent, channel_name="ch", agent_uid=1, user_uid=2,
        model="models/gemini-3.8-live-extended-thinking", thinking_level="low",
    )
    assert captured["mllm"]["params"]["model"] == "models/gemini-3.8-live-extended-thinking"
    assert captured["mllm"]["params"]["thinking_level"] == "low"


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


def test_gemini_4_live_routes_without_hand_rolled_url(fake_env, monkeypatch):
    agent = _fresh_agent_module()
    _, _, captured = _capture_start(
        monkeypatch, agent, channel_name="c", agent_uid=1, user_uid=2, model="gemini-4-live"
    )
    # The SDK supplies the GA url default; the recipe sets neither url nor headers.
    assert captured["mllm"]["url"] == "https://generativelanguage.googleapis.com"
    import inspect
    assert "agora-feature" not in inspect.getsource(agent)


def test_stop_uses_active_session_then_preview_fallback(fake_env, monkeypatch):
    agent = _fresh_agent_module()

    class FakeSession:
        stopped = False

        async def start(self):
            return "agent-xyz"

        async def stop(self):
            self.stopped = True

    session = FakeSession()
    from agora_agent.agentkit import Agent as AgoraAgent
    monkeypatch.setattr(AgoraAgent, "create_async_session", lambda self, **k: session)
    instance = agent.Agent()
    fallback_calls = []
    preview_features = []

    class FakePreviewAgents:
        async def stop(self, app_id, agent_id, request_options):
            fallback_calls.append((app_id, agent_id, request_options))

    def fake_create_preview_session_clients(client, features):
        preview_features.append(list(features))
        return FakePreviewAgents(), None

    monkeypatch.setattr(agent, "create_preview_session_clients",
        fake_create_preview_session_clients)
    monkeypatch.setattr(agent, "generate_convo_ai_token", lambda **kwargs: "fake-token")

    asyncio.run(instance.start(channel_name="ch", agent_uid=111, user_uid=222))
    asyncio.run(instance.stop("agent-xyz"))
    assert session.stopped is True
    assert fallback_calls == []

    asyncio.run(instance.stop("unknown-id"))
    assert preview_features == [["gemini"]]
    assert fallback_calls == [(
        fake_env["AGORA_APP_ID"],
        "unknown-id",
        {"additional_headers": {"Authorization": "agora token=fake-token"}},
    )]


def _join_body(monkeypatch, agent_module, **start_kwargs):
    """Run the real SDK session against a recording transport; return the /join body."""
    from agora_agent import Area, AsyncAgora

    requests = []

    def handle(request):
        requests.append(request)
        return httpx.Response(200, json={"agent_id": "a1"})

    instance = agent_module.Agent()
    instance.client = AsyncAgora(
        area=Area.US,
        app_id="0" * 32,
        app_certificate="1" * 32,
        httpx_client=httpx.AsyncClient(transport=httpx.MockTransport(handle)),
    )
    asyncio.run(instance.start(**start_kwargs))
    assert len(requests) == 1
    return json.loads(requests[0].content)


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

PROPERTY_KEYS = [
    "advanced_features", "agent_rtc_uid", "channel", "mllm",
    "parameters", "remote_rtc_uids", "token",
]


@pytest.mark.parametrize(
    "model,extra,params",
    [
        ("models/gemini-live-1", {}, {"model": "models/gemini-live-1", "voice": "Puck", "instructions": PROMPT, **TRANSCRIBE}),
        ("gemini-4-live", {}, {"model": "gemini-4-live", "voice": "Puck", "instructions": PROMPT, **TRANSCRIBE}),
        (
            "gemini-4-live",
            {"thinking_level": "medium"},
            {"model": "gemini-4-live", "voice": "Puck", "instructions": PROMPT, "thinking_level": "medium", **TRANSCRIBE},
        ),
        (
            "models/gemini-3.8-live",
            {},
            {"model": "models/gemini-3.8-live", "voice": "Puck", "instructions": PROMPT, **TRANSCRIBE},
        ),
        (
            "models/gemini-3.8-live-extended-thinking",
            {"thinking_level": "low"},
            {"model": "models/gemini-3.8-live-extended-thinking", "voice": "Puck", "instructions": PROMPT, "thinking_level": "low", **TRANSCRIBE},
        ),
    ],
)
def test_join_body_matches_the_ga_gemini_body(fake_env, monkeypatch, model, extra, params):
    agent = _fresh_agent_module()
    body = _join_body(monkeypatch, agent, channel_name="ch", agent_uid=1, user_uid=2, model=model, **extra)
    props = body["properties"]
    assert sorted(props) == PROPERTY_KEYS
    for absent in ("asr", "llm", "tts", "idle_timeout", "enable_string_uid", "greeting", "turn_detection"):
        assert absent not in props
    # RTM + transcribe flags + metrics/error flags match the original recipe.
    # MLLM is on via advanced_features.enable_mllm, never mllm.enable: with
    # mllm.enable in the body RTM message.metrics (ttfb) never arrive.
    assert props["advanced_features"] == {"enable_mllm": True, "enable_rtm": True}
    assert props["parameters"] == {
        "audio_scenario": "default",
        "data_channel": "rtm",
        "enable_error_message": True,
        "enable_metrics": True,
    }
    assert sorted(props["mllm"]) == ["api_key", "greeting_message", "params", "url", "vendor"]
    assert props["mllm"]["greeting_message"] == GREETING
    assert "enable" not in props["mllm"]
    assert props["mllm"]["vendor"] == "gemini"
    assert props["mllm"]["url"] == "https://generativelanguage.googleapis.com"
    assert props["mllm"]["params"] == params


def test_duplex_join_body(fake_env, monkeypatch):
    agent = _fresh_agent_module()
    body = _join_body(
        monkeypatch, agent, channel_name="ch", agent_uid=1, user_uid=2,
        model="models/gemini-live-duplex-1", thinking_level="low",
    )
    props = body["properties"]
    assert sorted(props) == PROPERTY_KEYS
    assert props["advanced_features"] == {"enable_mllm": True, "enable_rtm": True}
    mllm = props["mllm"]
    assert "enable" not in mllm
    assert sorted(mllm) == ["api_key", "greeting_message", "params", "turn_detection", "url", "vendor"]
    assert mllm["vendor"] == "gemini_duplex"
    assert mllm["url"] == "wss://generativelanguage.googleapis.com/v1beta/interactions/live"
    assert mllm["turn_detection"] == {"mode": "server_vad"}
    assert mllm["greeting_message"] == GREETING
    assert mllm["params"] == {"model": "models/gemini-live-duplex-1", "instructions": PROMPT, "thinking_level": "low"}
