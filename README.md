# agora-gemini-mllm-python

A voice agent powered by Gemini Live Duplex 1 (`GeminiLiveDuplexModels.LIVE_DUPLEX_1`) and Agora Conversational AI. A Next.js client talks to a FastAPI backend that uses the Agora Python Agent SDK (`agora-agents`). The agent greets you first, and the page shows a live transcript, agent state, and latency metrics.

![Model dropdown and thinking-level slider](docs/images/quickstart.gif)

Looking for the original standalone Gemini 3.8 Live version? It's on the [gemini-live-3.8](https://github.com/AgoraIO-Community/agora-gemini-mllm-python/tree/gemini-live-3.8) branch.

## Prerequisites

- Python 3.10+, [Bun](https://bun.sh), and Node.js 22+
- An Agora project with an App ID and App Certificate ([Agora Console](https://console.agora.io))
- A Google API key with access to the Gemini Live API

## Environment variables

| Variable | Where | Description |
| -------- | ----- | ----------- |
| `AGORA_APP_ID` | `server/.env.local` | Agora App ID |
| `AGORA_APP_CERTIFICATE` | `server/.env.local` | Agora App Certificate (server-side only) |
| `GOOGLE_API_KEY` | `server/.env.local` | Google API key (server-side only) |
| `AGENT_BACKEND_URL` | `web/.env.local` | URL the Next.js app forwards `/api/*` requests to |

See [`server/.env.example`](./server/.env.example) and [`web/.env.local.example`](./web/.env.local.example).

## Run locally

```bash
bun run setup
# Add AGORA_APP_ID, AGORA_APP_CERTIFICATE, and GOOGLE_API_KEY to server/.env.local
bun run dev:parallel
```

`bun run setup` creates `server/.env.local`, builds `server/venv`, and installs the web dependencies. FastAPI runs on `http://localhost:8110`; Next.js prints its own local URL, so open that one.

## How it works

- The browser calls `/api/*`, and Next.js rewrites those requests to FastAPI.
- FastAPI issues the RTC and RTM token and starts and stops the agent through the Agora Python Agent SDK.
- The agent uses a single provider (`GeminiLiveDuplex` for the default model, `GeminiLive` for the others); the prompt, greeting, and session settings are in `server/src/agent.py`.
- The browser joins the channel with Agora RTC and receives transcripts, state, and metrics over RTM.

## Models

The pre-call card has a model dropdown with five options:

| Model | Model ID | SDK class | Thinking level | Notes |
|---|---|---|---|---|
| **Gemini Live Duplex 1** (default) | `models/gemini-live-duplex-1` | `GeminiLiveDuplex` | Optional | Full-duplex. English (en-US) only, server VAD only, no conversation history or text input, prebuilt voices only. |
| Gemini Live 1 | `models/gemini-live-1` | `GeminiLive` | Optional | |
| Gemini 4 Live | `gemini-4-live` | `GeminiLive` | Optional | |
| Gemini 3.8 Live | `models/gemini-3.8-live` | `GeminiLive` | Not supported | A thinking level returns 400. |
| Gemini 3.8 Extended Thinking | `models/gemini-3.8-live-extended-thinking` | `GeminiLive` | Optional | |

The recipe pins the v3 SDK, `agora-agents==3.0.0b1`, and runs on the Conversational AI v3 platform (`https://agents.api.agora.io`). Every model starts as an ephemeral session; the SDK adds `agora-feature: gemini` for Duplex 1, Live 1 and 4 Live. The v2 version is on the [`v2` branch](https://github.com/AgoraIO-Community/agora-gemini-mllm-python/tree/v2). The SDK also supports `gemini-4-live-translate` for speech translation; this demo is conversational and does not offer it.

The code refers to the two new models through the SDK constants `GeminiLiveModels.LIVE_1` and `GeminiLiveDuplexModels.LIVE_DUPLEX_1`. For Duplex 1 the recipe sends none of the unsupported settings, and no transcription flags.

The page sends the choice in the `model` field of `POST /startAgent`. To change the default, edit `DEFAULT_MODEL` in `web/src/lib/models.ts` (and `DEFAULT_MODEL` in `server/src/agent.py` for requests without a model). Any other model returns 400.

## Thinking level

The pre-call card shows an optional thinking level (`low`, `medium`, or `high`) for Gemini Live 1, Gemini Live Duplex 1, Gemini 4 Live and Gemini 3.8 Extended Thinking. It is hidden for Gemini 3.8 Live, which rejects it with 400, so switching to that model clears it. When no level is set, it is left out and the model default applies.

## Test

```bash
cd server && venv/bin/python3 -m pip install -r requirements-dev.txt && venv/bin/python3 -m pytest tests
cd .. && bun run verify:web
```

These checks do not need cloud credentials.

## Deploy

Deploy `web/` and `server/` separately. Set `AGENT_BACKEND_URL` in the Next.js deployment to the public FastAPI URL, and keep `AGORA_APP_CERTIFICATE` and `GOOGLE_API_KEY` on the server.

More detail is in [ARCHITECTURE.md](./ARCHITECTURE.md) and [AGENTS.md](./AGENTS.md). Licensed under [MIT](./LICENSE).
