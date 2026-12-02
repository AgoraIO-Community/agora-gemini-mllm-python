# agora-gemini-mllm-python

Talk to Gemini 4 Live (`gemini-4-live`) through Agora Conversational AI. A Next.js voice client talks to a FastAPI backend that uses the Agora Python Agent SDK (`agora-agents`). One `GeminiLive` provider handles audio input and output end to end; there is no separate STT, LLM, or TTS stage.

> Looking for the Gemini 3.8 Live version? It's on the [gemini-live-3.8](https://github.com/AgoraIO-Community/agora-gemini-mllm-python/tree/gemini-live-3.8) branch.

This repo tracks the latest Gemini Live MLLM model, so its name stays the same as newer Gemini models land here. Today that model is Gemini 4 Live.

## What the demo does

The agent is Ada, a voice assistant that greets you first. In the browser you join a channel, talk to the agent, and see the live transcript, agent state, and latency metrics. An optional thinking-level select (Default, Low, Medium, High) is available before the call.

`POST /api/startAgent` carries `{ channelName, rtcUid, userUid, model, thinkingLevel? }`. `model` is always `gemini-4-live`, and the backend returns 400 for any other model or for a `thinkingLevel` other than `low`, `medium`, or `high`. When no thinking level is chosen it is omitted and the model default applies.

> **Live translation** (`gemini-4-live-translate`) has its own quickstart: [agora-gemini-4-live-translate-python](https://github.com/AgoraIO-Community/agora-gemini-4-live-translate-python).

## Prerequisites

- Python 3.10+, [Bun](https://bun.sh), and Node.js 22+.
- An Agora project with an App ID and App Certificate ([Agora Console](https://console.agora.io)).
- A Google API key with access to the Gemini Live API.

## Environment variables

| Variable | Where | Description |
| -------- | ----- | ----------- |
| `AGORA_APP_ID` | `server/.env.local` | Agora App ID |
| `AGORA_APP_CERTIFICATE` | `server/.env.local` | Agora App Certificate (keep server-side) |
| `GOOGLE_API_KEY` | `server/.env.local` | Google API key (keep server-side) |
| `PORT` | process env, optional | FastAPI port, default `8000` |
| `AGENT_BACKEND_URL` | `web/.env.local` (or the web deployment) | URL the Next.js app rewrites `/api/*` to |

Examples with placeholder values are in [`server/.env.example`](./server/.env.example) and [`web/.env.local.example`](./web/.env.local.example).

## Run locally

```bash
bun run setup   # creates server/.env.local, builds server/venv (installs agora-agents==2.16.0 from PyPI), installs web dependencies
# Fill AGORA_APP_ID, AGORA_APP_CERTIFICATE, and GOOGLE_API_KEY in server/.env.local.
bun run dev:parallel
```

FastAPI listens on `http://localhost:8110`. Next.js picks an available frontend port; open the Local URL it prints. The browser calls Next `/api/*` paths, which rewrite to FastAPI. Model and session settings live in `server/src/agent.py`.

## How it works

- The SDK builds the Gemini Live `/join` body and handles host routing and request headers for `gemini-4-live`; do not set the URL, voice, or headers yourself.
- The recipe adds RTM (so the UI receives transcripts, state, metrics, and errors), the Ada greeting and system prompt (`AGENT_GREETING` and `AGENT_INSTRUCTIONS` in `server/src/agent.py`), and the optional `thinking_level`.
- `asr`, `llm`, `tts`, and `mllm.enable` never appear in the body; the SDK turns MLLM on through `advanced_features.enable_mllm` so RTM latency metrics keep working.

## Verify

```bash
cd server && venv/bin/python3 -m pip install -r requirements-dev.txt && venv/bin/python3 -m pytest tests
cd ..
bun run verify:web
```

The API and proxy checks run without cloud credentials. For a real connection, start the demo with valid credentials, confirm the agent reaches `RUNNING`, and stop it.

## Deploy

Deploy `web/` and `server/` separately. Set `AGENT_BACKEND_URL` in the Next.js deployment to the public FastAPI backend URL. Keep `AGORA_APP_CERTIFICATE` and `GOOGLE_API_KEY` on the server.

See [ARCHITECTURE.md](./ARCHITECTURE.md), [AGENTS.md](./AGENTS.md), and the [recipe contract](./docs/ai/RECIPE.md) for the request flow and extension points. Licensed under [MIT](./LICENSE).
