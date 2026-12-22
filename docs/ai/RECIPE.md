---
recipe_version: 0.1.0
recipe_slug: agora-gemini-mllm-python
recipe_name: Gemini Live Voice Agent for Python
recipe_status: experimental
extension_points:
  - id: api.routes
    name: Browser-facing API routes
  - id: agent.managed-config
    name: Gemini Live model (dropdown, default Gemini Live Duplex 1, plus Gemini Live 1, Gemini 4 Live and the 3.8 models), thinking level, prompt, VAD, and voice
  - id: web.conversation-ui
    name: Conversation UI panels and controls
  - id: verification.contracts
    name: Contract and local smoke verification
invariants:
  - id: api.rewrite-boundary
    summary: Browser calls stay on /api/* and Next rewrites to FastAPI.
  - id: secrets.server-only
    summary: Agora App Certificate and the Google API key stay in the Python backend.
  - id: token.uid-concrete
    summary: Backend resolves missing, zero, or negative UIDs before issuing RTC+RTM tokens.
stable_contracts:
  - id: env.required
    summary: AGORA_APP_ID, AGORA_APP_CERTIFICATE, and GOOGLE_API_KEY are required by FastAPI ; AGENT_BACKEND_URL is required by deployed web rewrites.
  - id: api.core-routes
    summary: GET /api/get_config, POST /api/startAgent, and POST /api/stopAgent remain the browser-facing contract.
  - id: response.envelope
    summary: Successful backend responses use { code, msg, data }.
---

# Gemini Live Voice Agent (Python)

## Goal

Build and run a conversational voice agent on Gemini Live Duplex 1 (`GeminiLiveDuplexModels.LIVE_DUPLEX_1`). A Next.js web client joins an Agora channel, a FastAPI backend issues tokens and starts the agent through the `agora-agents` Python SDK, and the agent greets the user first. The page shows a live transcript, agent state and latency metrics. The pre-call card has a model dropdown (Gemini Live Duplex 1 is the default, plus Gemini Live 1, Gemini 4 Live, Gemini 3.8 Live and Gemini 3.8 Extended Thinking) and an optional thinking level (`low`, `medium`, `high`) that shows only for models that take one; it is omitted when unset. The original standalone Gemini 3.8 version lives on the [gemini-live-3.8](https://github.com/AgoraIO-Community/agora-gemini-mllm-python/tree/gemini-live-3.8) branch.

Read the repo source before changing it. Do not rebuild the Agora integration from memory.

## Stack and prerequisites

- Python 3.10+ and [Bun](https://bun.sh). Node.js 22+ for the Next.js build.
- Backend: FastAPI, uvicorn, `agora-agents==3.0.0b1` (the v3 SDK, a PyPI pre-release pinned exactly in `server/requirements.txt` and `pyproject.toml`). The v2 recipe lives on the `v2` branch.
- Web: Next.js 16, React 19, `agora-rtc-sdk-ng`, `agora-rtm`, `agora-agent-client-toolkit` 2.10.0, `agora-agent-uikit` 1.1.0.
- An Agora project with an App ID and App Certificate ([Agora Console](https://console.agora.io)).
- A Google API key with access to the Gemini Live API.

## Quick start

```bash
git clone https://github.com/AgoraIO-Community/agora-gemini-mllm-python.git
cd agora-gemini-mllm-python
bun run setup
```

`bun run setup` copies `server/.env.example` to `server/.env.local`, creates `server/venv`, installs `server/requirements.txt` and runs `bun install`. Edit `server/.env.local`:

| Variable | Required | Meaning |
| -------- | -------- | ------- |
| `AGORA_APP_ID` | Yes | Agora App ID |
| `AGORA_APP_CERTIFICATE` | Yes | Agora App Certificate, server only |
| `GOOGLE_API_KEY` | Yes | Google API key for Gemini Live, server only |

Two optional variables: `PORT` sets the backend port at launch (default `8000`), and `AGENT_BACKEND_URL` (see `web/.env.local.example`, `http://localhost:8000`) tells Next.js where to forward `/api/*`. The root dev scripts set `AGENT_BACKEND_URL` for you. A separately deployed web app must set it.

Run both processes:

```bash
bun run dev
```

This starts FastAPI on `http://localhost:8000` and Next.js; open the URL that Next.js prints (normally `http://localhost:3000`). To run on other ports, use `bun run dev:parallel`, which starts FastAPI on `8110` and Next.js against it.

## Architecture

Key files, relative to the repo root:

- [server/src/server.py](../../server/src/server.py): FastAPI routes, token generation, error mapping.
- [server/src/agent.py](../../server/src/agent.py): builds and starts the Gemini Live agent; holds the prompt and greeting.
- [web/next.config.ts](../../web/next.config.ts): rewrites `/api/get_config`, `/api/startAgent`, `/api/stopAgent` to FastAPI.
- [web/src/services/api.ts](../../web/src/services/api.ts): browser fetch helpers.
- [web/src/components/LandingPage.tsx](../../web/src/components/LandingPage.tsx): config fetch, agent start, RTM login, token renewal, teardown.
- [web/src/components/ConversationComponent.tsx](../../web/src/components/ConversationComponent.tsx): RTC join, microphone, transcript, state and metrics listeners.
- [web/src/components/ModelChoice.tsx](../../web/src/components/ModelChoice.tsx): model dropdown plus thinking-level slider, built on the custom listbox in [web/src/components/ModelSelect.tsx](../../web/src/components/ModelSelect.tsx). Model list, default model and thinking levels are in [web/src/lib/models.ts](../../web/src/lib/models.ts).

Flow:

1. The browser calls `GET /api/get_config`. Next.js rewrites it to FastAPI, which returns an RTC+RTM token, the user UID, a channel name and an agent UID.
2. The browser calls `POST /api/startAgent`. FastAPI starts the agent in that channel through `agora-agents`.
3. Agora Conversational AI connects to Gemini Live using `GOOGLE_API_KEY` and joins the channel as the agent.
4. The browser joins the channel with RTC, publishes the microphone, logs in to RTM, and renders transcripts, agent state and metrics from RTM messages.
5. On end call the browser calls `POST /api/stopAgent` and releases media.

## How the agent is configured

`Agent.start` in `server/src/agent.py` builds one Gemini provider and attaches it with `with_mllm`:

```python
mllm_kwargs = dict(api_key=self.google_api_key, model=model)  # DEFAULT_MODEL is Gemini Live Duplex 1
if thinking_level is not None:
    mllm_kwargs["thinking_level"] = thinking_level   # low, medium or high
if model == GeminiLiveDuplexModels.LIVE_DUPLEX_1:
    mllm = GeminiLiveDuplex(**mllm_kwargs)           # vendor gemini_duplex, server VAD
else:
    mllm = GeminiLive(transcribe_agent=True, transcribe_user=True, **mllm_kwargs)

agora_agent = AgoraAgent(
    client=self.client,
    instructions=AGENT_INSTRUCTIONS,   # agent.instructions
    greeting=AGENT_GREETING,           # agent.greeting, spoken first
).with_mllm(mllm)

session = agora_agent.create_async_session(
    channel=channel_name, agent_uid=str(agent_uid),
    remote_uids=[str(user_uid)], max_duration=3600,  # seconds; replaces v2 expires_in
    audio_scenario="chorus",  # sent as transport.audio_scenario
)
agent_id = await session.start()  # ephemeral v3 session; agora-feature: gemini added by the SDK when needed
```

`AGENT_INSTRUCTIONS` and `AGENT_GREETING` are constants at the top of `agent.py`. Five models are accepted: `models/gemini-live-duplex-1` (Gemini Live Duplex 1, the default, `DEFAULT_MODEL`), `models/gemini-live-1` (Gemini Live 1), `gemini-4-live`, `models/gemini-3.8-live` and `models/gemini-3.8-live-extended-thinking` (SDK constants `GeminiLiveDuplexModels.LIVE_DUPLEX_1`, `GeminiLiveModels.LIVE_1`, `GeminiLiveModels.LIVE_4`, `LIVE_38`, `LIVE_38_EXTENDED_THINKING`; use the constants; the recipe pins `agora-agents==3.0.0b1`). Duplex 1 is not a `GeminiLive` model: the recipe builds a `GeminiLiveDuplex` (vendor `gemini_duplex`, Interactions API url, server VAD always sent) with only the API key and optional thinking level. It is English (en-US) only, takes no conversation history or text input, and only prebuilt voices, so no voice, language or Google Search is set; transcription flags are `GeminiLive`-only and not passed. The greeting and system prompt apply to all of them. Every model runs as an ephemeral v3 session; the SDK adds `agora-feature: gemini` for duplex, Gemini Live 1 and Gemini 4 Live.

API contract (FastAPI, reached by the browser as `/api/*`). Successful responses use `{ "code": 0, "msg": "success", "data": ... }`.

| Route | Input | Output |
| ----- | ----- | ------ |
| `GET /get_config` | query `channel?`, `uid?` (missing, zero or negative `uid` is replaced by a generated one) | `data.app_id`, `data.token`, `data.uid`, `data.channel_name`, `data.agent_uid` |
| `POST /startAgent` | `{ channelName, rtcUid, userUid, model, thinkingLevel? }` | `data.agent_id`, `data.channel_name`, `data.status` |
| `POST /stopAgent` | `{ agentId }` | `{ code: 0, msg: "success" }` |

`model` is optional and defaults to `models/gemini-live-duplex-1`; it may also be `models/gemini-live-1`, `gemini-4-live`, `models/gemini-3.8-live` or `models/gemini-3.8-live-extended-thinking`. Any other value gets a 400 that lists the supported models. `thinkingLevel` must be `low`, `medium` or `high`; leave it out for the model default. It is allowed for `models/gemini-live-1`, `models/gemini-live-duplex-1`, `gemini-4-live` and `models/gemini-3.8-live-extended-thinking`; `models/gemini-3.8-live` returns 400. The v3 API has no `output_audio_codec`; a v2 `parameters` field is ignored.

## Customize

- Persona and greeting: edit `AGENT_INSTRUCTIONS` and `AGENT_GREETING` in `server/src/agent.py`.
- Model dropdown (a custom listbox): options live in `MODELS` in `web/src/lib/models.ts`, each with a label, a hint line and whether it takes a thinking level. Change the preselected model with `DEFAULT_MODEL` there. To remove an option, delete its entry; to offer only one model, keep a single entry and drop `<ModelSelect>` from `<ModelChoice>`. Server side, `DEFAULT_MODEL` (used when a request has no `model`) and the accepted list `DEMO_MODELS` are in `server/src/agent.py`; `THINKING_MODELS` lists the models that take a thinking level.
- Default thinking level: the web client sends none until the user picks one. Set the initial state in `web/src/components/LandingPage.tsx` (`useState<ThinkingLevel | undefined>`), or default `thinking_level` in `server/src/agent.py`. Levels are listed in `web/src/lib/models.ts` and `THINKING_LEVELS` in `agent.py`.
- Voice: the SDK default is `Puck`. `GeminiLive` accepts a `voice` argument; pass it in `mllm_kwargs` in `agent.py`.
- Session options: change `create_async_session(...)` (`max_duration`, `idle_timeout`, `audio_scenario`) in `agent.py`. v3 has no `parameters` or `advanced_features`; RTM delivery is always on. Keep secrets in `server/.env.local`.
- Ports: set `PORT` for FastAPI and point `AGENT_BACKEND_URL` at it (`dev:parallel` does this on `8110`).
- UI: edit components under `web/src/components/`. Keep RTC and RTM lifecycle in `LandingPage.tsx` and `ConversationComponent.tsx`.
- New API route: add it in `server/src/server.py`, add a rewrite in `web/next.config.ts`, add a helper in `web/src/services/api.ts`, then extend `web/scripts/verify-api-contracts.ts`.

## Verify

No live Agora or Google calls are needed for these:

```bash
bun run verify          # doctor, API contract checks, Next.js build
bun run build           # Next.js production build
bun run verify:backend  # py_compile of server/src/server.py and agent.py
bun run verify:local    # full local suite; needs server/.env.local with all three variables set
```

Backend unit tests (after `pip install -r server/requirements-dev.txt` in `server/venv`): `cd server && venv/bin/python3 -m pytest`.

Success means every command exits 0. In a live run, the page connects, the agent speaks the greeting, and the transcript, agent state and metrics panels update during the conversation.

## Gotchas

- Do not set the endpoint URL or headers by hand. The SDK starts an ephemeral v3 session and adds `agora-feature: gemini` from the model name alone.
- `agora-agents==3.0.0b1` drops `thinking_level` for plain `models/gemini-3.8-live`; the recipe rejects one with a 400 instead.
- `GOOGLE_API_KEY`, `AGORA_APP_ID` and `AGORA_APP_CERTIFICATE` are all required. If one is missing, the backend still starts but every route returns 500.
- The thinking-level step slider (Default, Low, Medium, High) is hidden for Gemini 3.8 Live, and `LandingPage.handleModelChange` clears the level when you switch to it, so the request never carries one. If you add a model, set its `thinking` flag in `MODELS` to match `THINKING_MODELS` on the server.
- A model outside `models/gemini-live-duplex-1`, `models/gemini-live-1`, `gemini-4-live`, `models/gemini-3.8-live` and `models/gemini-3.8-live-extended-thinking` (including `gemini-4-live-translate`), or a `thinkingLevel` other than `low`, `medium` or `high`, is rejected with a 400. So is any thinking level with `models/gemini-3.8-live`.
- Do not add `web/app/api/**/route.ts`. Next.js must only rewrite `/api/*`; `verify:web:api` fails otherwise.
- Without `AGENT_BACKEND_URL`, Next.js registers no rewrites and every `/api/*` call returns 404.
- The token must be issued for a concrete non-zero UID. RTM login rejects UID 0.
- The agent runs with `enable_metrics` on, so latency metrics arrive over RTM. They only show if RTM login succeeds.
- Active sessions are held in memory in `Agent._sessions`. A backend restart loses them; stop then falls back to the stateless SDK call by `agent_id`.
- CORS is open (`allow_origins=["*"]`). Restrict it before exposing the backend publicly.
- Keep `AGORA_APP_CERTIFICATE` and `GOOGLE_API_KEY` on the server. Never put them in `web/`.

## Related docs

- [L0 repo card](L0_repo_card.md)
- [L1 setup](L1/01_setup.md)
- [L1 architecture](L1/02_architecture.md)
- [L1 code map](L1/03_code_map.md)
- [L1 workflows](L1/05_workflows.md)
- [L1 interfaces](L1/06_interfaces.md)
- [L1 gotchas](L1/07_gotchas.md)
- [Managed agent config](L1/L2/managed_agent_config.md)
- [Session lifecycle](L1/L2/session_lifecycle.md)
- [Verification scripts](L1/L2/verification_scripts.md)
- [From-scratch bootstrap](L1/L2/from_scratch_bootstrap.md)
