# Gemini Live Agent Config

Read this when changing the Python demo's model or session options.

`server/src/agent.py` reads only `AGORA_APP_ID`, `AGORA_APP_CERTIFICATE`, and
`GOOGLE_API_KEY` from `server/.env.local`. It constructs `AsyncAgora` and an
`AgoraAgent` with one MLLM provider. The default model is `models/gemini-live-duplex-1`
(`GeminiLiveDuplexModels.LIVE_DUPLEX_1`, `DEFAULT_MODEL`, built with `GeminiLiveDuplex`, vendor `gemini_duplex`; English only, server VAD only, no history or text input, prebuilt voices only; no voice, language, or transcription flags are set); `models/gemini-live-1` (`GeminiLiveModels.LIVE_1`), `gemini-4-live` (`LIVE_4`), `models/gemini-3.8-live` (`LIVE_38`) and `models/gemini-3.8-live-extended-thinking` (`LIVE_38_EXTENDED_THINKING`) are also accepted via the request `model` field. Every model starts as an ephemeral v3 session
(`POST /v1/projects/{appid}/sessions/ephemeral` on `https://agents.api.agora.io`). The SDK supplies the
Gemini url, voice `Puck` and, for the early access models, the `agora-feature: gemini` header; do not set
url, voice, or headers in the recipe.

- All supported models: `AGENT_INSTRUCTIONS` is sent as `agent.instructions` and `AGENT_GREETING` as `agent.greeting` (set on `AgoraAgent(instructions=..., greeting=...)`), so the agent speaks first. An optional `thinking_level` (`low`, `medium`, `high`, checked against `GEMINI_THINKING_LEVELS`) goes to `GeminiLive(thinking_level=...)` or `GeminiLiveDuplex(thinking_level=...)` and is sent as `mllm.params.thinking_level`; when unset it is omitted. Thinking level is accepted for `models/gemini-live-1`, `models/gemini-live-duplex-1`, `gemini-4-live` and `models/gemini-3.8-live-extended-thinking` only; plain `models/gemini-3.8-live` returns 400 (`agora-agents` 3.0.0b1 would drop it anyway).

The v3 body is `agent {instructions, greeting {mode: text, text}, pipeline {mode: realtime, mllm {vendor, model, credential {mode: byok, fields {api_key}}, params {voice: Puck, transcribe_agent, transcribe_user, optional thinking_level}}}}`, `transport {type: rtc, channel, uid, subscribe_uids, token, audio_scenario: chorus}` and `lifecycle {max_duration_ms: 3600000}`, sent to `POST /v1/projects/{appid}/sessions/ephemeral` on `https://agents.api.agora.io`. Duplex sends `vendor: gemini_duplex`, the Interactions `url`, `params {optional thinking_level}` and `pipeline.turn_detection {type: server_vad}`. The SDK adds `agora-feature: gemini` for the early access models (duplex, `models/gemini-live-1`, `gemini-4-live`); the 3.8 models need no header. `asr`, `llm` and `tts` never appear. v3 always delivers transcripts, agent state, metrics and errors over RTM, so there are no
`parameters` or `advanced_features`. `mllm.params.transcribe_agent`/`transcribe_user` feed the web
transcript panel (the web dropdown sends the model; the level is hidden and never sent for plain 3.8).
Session options bind the agent UID and requester UID to one RTC channel with `max_duration=3600`
(seconds), matching the one-hour client token. The service stores active sessions for stop calls and
falls back to `client.stop_agent(agent_id)` (`sessions/{id}:stop`) for unknown IDs; 404 and 409
`TaskNotRunning` count as already stopped.

Verify with `server/venv/bin/python3 -m pytest server/tests` from the demo root.
A live check should start an agent, confirm its session status is
`running`, and stop it in a `finally` block.
