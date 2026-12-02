# agora-gemini-mllm-python

A voice agent powered by Gemini 4 Live (`gemini-4-live`) and Agora Conversational AI. A Next.js client talks to a FastAPI backend that uses the Agora Python Agent SDK (`agora-agents`). The agent greets you first, and the page shows a live transcript, agent state, and latency metrics.

Looking for the Gemini 3.8 Live version? It's on the [gemini-live-3.8](https://github.com/AgoraIO-Community/agora-gemini-mllm-python/tree/gemini-live-3.8) branch.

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
- The agent uses a single `GeminiLive` provider; the prompt, greeting, and session settings are in `server/src/agent.py`.
- The browser joins the channel with Agora RTC and receives transcripts, state, and metrics over RTM.

## Models

Gemini 4 Live (`gemini-4-live`) is the default. `models/gemini-3.8-live` and `models/gemini-3.8-live-extended-thinking` are also supported: send one in the `model` field of `POST /startAgent`, or change `DEFAULT_MODEL` in `server/src/agent.py`. Any other model returns 400. The web page always uses `gemini-4-live`.

## Thinking level

The pre-call card has an optional thinking level (`low`, `medium`, or `high`). When it is not set, it is left out and the model default applies. It applies to `gemini-4-live` and `models/gemini-3.8-live-extended-thinking`; `models/gemini-3.8-live` rejects it with 400.

## Test

```bash
cd server && venv/bin/python3 -m pip install -r requirements-dev.txt && venv/bin/python3 -m pytest tests
cd .. && bun run verify:web
```

These checks do not need cloud credentials.

## Deploy

Deploy `web/` and `server/` separately. Set `AGENT_BACKEND_URL` in the Next.js deployment to the public FastAPI URL, and keep `AGORA_APP_CERTIFICATE` and `GOOGLE_API_KEY` on the server.

More detail is in [ARCHITECTURE.md](./ARCHITECTURE.md) and [AGENTS.md](./AGENTS.md). Licensed under [MIT](./LICENSE).
