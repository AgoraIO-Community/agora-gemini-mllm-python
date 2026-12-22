"""FastAPI route tests via TestClient + FakeAgent (no Agora cloud)."""
import pytest


def test_get_config_returns_envelope_and_token(client):
    response = client.get("/get_config")
    assert response.status_code == 200
    body = response.json()
    assert body["code"] == 0
    assert body["msg"] == "success"
    data = body["data"]
    assert data["app_id"] == "0123456789abcdef0123456789abcdef"
    assert isinstance(data["token"], str) and len(data["token"]) > 0
    assert data["uid"] and data["uid"] != "0"
    assert data["channel_name"].startswith("ai-conversation-")
    assert data["agent_uid"]


def test_get_config_remaps_zero_uid_and_honors_channel(client):
    response = client.get("/get_config", params={"uid": 0, "channel": "test-channel"})
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["uid"] != "0"
    assert data["channel_name"] == "test-channel"


def test_start_agent_calls_agent_and_returns_shape(client):
    response = client.post(
        "/startAgent",
        json={"channelName": "ch", "rtcUid": 111, "userUid": 222},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["code"] == 0
    assert body["data"] == {
        "agent_id": "fake-agent-111",
        "channel_name": "ch",
        "status": "started",
    }
    assert client.fake_agent.started == [("ch", 111, 222)]
    assert client.fake_agent.selection == ("models/gemini-live-duplex-1", None)


def test_start_agent_forwards_thinking_level(client):
    response = client.post("/startAgent", json={
        "channelName": "ch", "rtcUid": 111, "userUid": 222, "model": "gemini-4-live", "thinkingLevel": "high",
    })
    assert response.status_code == 200
    assert client.fake_agent.selection == ("gemini-4-live", "high")


def test_start_agent_validation_errors_are_400_with_real_agent(fake_env, server_module):
    """Wire the real Agent (no cloud: validation fails before any request)."""
    from fastapi.testclient import TestClient
    import agent as agent_module

    server_module.agent = agent_module.Agent()
    http = TestClient(server_module.app)
    base = {"channelName": "ch", "rtcUid": 111, "userUid": 222}
    for extra in (
        {"model": "gemini-4-live", "thinkingLevel": "max"},
        {"thinkingLevel": "HIGH"},
        {"model": "unknown"},
        {"model": "gemini-4-live-translate"},
        {"model": "models/gemini-3.8-live", "thinkingLevel": "low"},
    ):
        response = http.post("/startAgent", json={**base, **extra})
        assert response.status_code == 400, extra
        if extra.get("model") in ("unknown", "gemini-4-live-translate"):
            assert "models/gemini-3.8-live-extended-thinking" in response.json()["detail"]
        if extra.get("model") == "models/gemini-3.8-live":
            assert "thinking level is not supported by models/gemini-3.8-live" in response.json()["detail"]


def test_start_agent_forwards_38_models(client):
    for model, level in (("models/gemini-live-duplex-1", "medium"), ("models/gemini-3.8-live", None), ("models/gemini-3.8-live-extended-thinking", "low")):
        body = {"channelName": "ch", "rtcUid": 111, "userUid": 222, "model": model}
        if level:
            body["thinkingLevel"] = level
        assert client.post("/startAgent", json=body).status_code == 200
        assert client.fake_agent.selection == (model, level)


def test_start_agent_ignores_v2_parameters(client):
    # v3 has no output_audio_codec; a client that still sends parameters is not rejected.
    response = client.post(
        "/startAgent",
        json={
            "channelName": "ch",
            "rtcUid": 111,
            "userUid": 222,
            "parameters": {"output_audio_codec": "opus"},
        },
    )
    assert response.status_code == 200
    assert client.fake_agent.started[-1] == ("ch", 111, 222)


@pytest.mark.parametrize(
    "query",
    ["/get_config?uid=2147483648", "/get_config?channel=" + "c" * 65],
)
def test_get_config_rejects_values_beyond_rtc_limits(client, query):
    assert client.get(query).status_code == 400


def test_stop_agent(client):
    response = client.post("/stopAgent", json={"agentId": "fake-agent-111"})
    assert response.status_code == 200
    assert response.json()["code"] == 0
    assert client.fake_agent.stopped == ["fake-agent-111"]


def test_value_error_maps_to_400(client, server_module):
    class BadAgent:
        async def start(self, **kwargs):
            raise ValueError("bad input")

        async def stop(self, *args):
            pass

    server_module.agent = BadAgent()
    response = client.post(
        "/startAgent", json={"channelName": "c", "rtcUid": 1, "userUid": 2}
    )
    assert response.status_code == 400
    assert "bad input" in response.json()["detail"]


def test_runtime_error_maps_to_500(client, server_module):
    class BoomAgent:
        async def start(self, **kwargs):
            raise RuntimeError("explode")

        async def stop(self, *args):
            pass

    server_module.agent = BoomAgent()
    response = client.post(
        "/startAgent", json={"channelName": "c", "rtcUid": 1, "userUid": 2}
    )
    assert response.status_code == 500


def test_misconfigured_agent_returns_500(client, server_module):
    server_module.agent = None
    assert client.get("/get_config").status_code == 500
    assert (
        client.post(
            "/startAgent", json={"channelName": "c", "rtcUid": 1, "userUid": 2}
        ).status_code
        == 500
    )
    assert client.post("/stopAgent", json={"agentId": "x"}).status_code == 500
