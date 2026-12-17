# Gemini Live Agent Config

Read this when changing the Python demo's model or session options.

`server/src/agent.py` reads only `AGORA_APP_ID`, `AGORA_APP_CERTIFICATE`, and
`GOOGLE_API_KEY` from `server/.env.local`. It constructs `AsyncAgora` and an
`AgoraAgent` with one MLLM provider. The default model is `models/gemini-live-duplex-1`
(`GeminiLiveDuplexModels.LIVE_DUPLEX_1`, `DEFAULT_MODEL`, built with `GeminiLiveDuplex`, vendor `gemini_duplex`; English only, server VAD only, no history or text input, prebuilt voices only; no voice, language, or transcription flags are set); `models/gemini-live-1` (`GeminiLiveModels.LIVE_1`), `gemini-4-live` (`LIVE_4`), `models/gemini-3.8-live` (`LIVE_38`) and `models/gemini-3.8-live-extended-thinking` (`LIVE_38_EXTENDED_THINKING`) are also accepted via the request `model` field. The Gemini Live models follow the GA
Gemini Live path: the SDK sends the standard Gemini Live body (`advanced_features.enable_mllm` with no `mllm.enable`, url
`https://generativelanguage.googleapis.com`, voice `Puck`, `parameters.audio_scenario: "default"`)
and picks the host and headers from the model name; do not set url, voice, or headers in the recipe.

- All supported models: `AGENT_INSTRUCTIONS` is sent as `mllm.params.instructions` and `AGENT_GREETING` as `mllm.greeting_message` (typed `GeminiLive` options), so the agent speaks first. An optional `thinking_level` (`low`, `medium`, `high`, checked against `GEMINI_THINKING_LEVELS`) goes to `GeminiLive(thinking_level=...)` and is sent as `mllm.params.thinking_level`; when unset it is omitted. Thinking level is accepted for `models/gemini-live-1`, `models/gemini-live-duplex-1`, `gemini-4-live` and `models/gemini-3.8-live-extended-thinking` only; plain `models/gemini-3.8-live` returns 400.

The SDK's GA Gemini Live body is sent, plus RTM (`advanced_features.enable_rtm`, merged with the SDK's `enable_mllm`,
`parameters.data_channel="rtm"`) plus `mllm.params.transcribe_agent`/`transcribe_user`
and `parameters.enable_metrics`/`enable_error_message`, matching the original recipe, for the web
transcript, latency, and error panels, plus the greeting, prompt, and optional thinking level (the web dropdown sends the model; the level is hidden and never sent for plain 3.8). No turn detection, failure message,
tools, idle timeout, or string-uid keys are sent. `asr`, `llm`, and `tts` never appear. Session
options bind the agent UID and requester UID to one RTC channel with a one-hour token. The service stores active sessions
for stop calls and has a fallback that builds a stateless client when needed.

Verify with `server/venv/bin/python3 -m pytest server/tests` from the demo root.
A live check should start an agent, confirm its session `get_info().status` is
`RUNNING`, and stop it in a `finally` block.
