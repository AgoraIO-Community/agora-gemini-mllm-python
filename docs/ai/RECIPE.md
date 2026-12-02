---
recipe_version: 0.1.0
recipe_slug: agora-gemini-mllm-python
recipe_name: Gemini 4 Live Voice Agent for Python
recipe_status: experimental
extension_points:
  - id: api.routes
    name: Browser-facing API routes
  - id: agent.managed-config
    name: Gemini Live model, thinking level, prompt, VAD, and voice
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

# Recipe Contract

> Looking for the Gemini 3.8 Live version? It's on the [gemini-live-3.8](https://github.com/AgoraIO-Community/agora-gemini-mllm-python/tree/gemini-live-3.8) branch. This repo tracks the latest Gemini Live MLLM model, which is currently Gemini 4 Live.

This recipe (`agora-gemini-mllm-python`) defines the reusable surface for a Python-backed Agora Conversational AI quickstart with a Next.js web client.

## Recipe Role

- Role: `base` quickstart recipe.
- Target audience: developers bootstrapping a production-style Conversational AI app with a Python FastAPI backend and Next.js web client.
- Reuse model: run `bun run setup` (installs the published `agora-agents==2.16.0` from PyPI), configure three secrets, run, then customize the MLLM or UI.

## Recipe Scope

This base recipe provides a copyable split-process starter with:

- Python FastAPI token generation and managed agent lifecycle.
- Next.js browser UI with RTC audio, RTM events, transcript, metrics, and connection status.
- Rewrite-only `/api/*` browser facade that hides backend placement.
- One Gemini Live MLLM (`gemini-4-live`) handles voice end to end; live translation is the separate `agora-gemini-4-live-translate-python` recipe; there is no separate STT, LLM, or TTS stage.
- Contract and local smoke verification that do not require live Agora calls.

## Baseline Implementation Guidance

This Gemini demo is adapted from the Python-backed Agora quickstart. Use its source and progressive disclosure docs as the starting point for further customization.

Do not recreate Agora ConvoAI integration from memory. Provider schemas, SDK builder fields, token behavior, and RTM event details can drift. For a new baseline implementation, follow [L1/L2/from_scratch_bootstrap.md](L1/L2/from_scratch_bootstrap.md) while copying verified patterns from this repo.

## Extension Points

| ID | Surface | How to extend | Required follow-up |
| -- | ------- | ------------- | ------------------ |
| `api.routes` | `server/src/server.py`, `web/next.config.ts`, `web/src/services/api.ts` | Add FastAPI route, add rewrite, add browser fetch helper. | Extend `web/scripts/verify-api-contracts.ts`; add smoke coverage if the route belongs in local verification. |
| `agent.managed-config` | `server/src/agent.py` | Change the model wiring. The `/join` body is intentionally minimal (the SDK's GA Gemini Live body plus RTM, plus the `gemini-4-live` greeting and prompt from `AGENT_GREETING`/`AGENT_INSTRUCTIONS` and its optional thinking level); do not add other optional keys without updating the key-set test. Keep the persona text in step with the Next.js and Go recipes. The browser always sends `gemini-4-live` and an optional `thinkingLevel`. | Run backend and local FastAPI checks; keep secrets in `server/.env.example`. |
| `web.conversation-ui` | `web/src/components/*`, `web/src/lib/conversation.ts` | Customize pre-call, transcript, metrics, connection status, microphone, or visualizer UI. | Preserve RTC/RTM lifecycle ownership and transcript UID normalization. |
| `verification.contracts` | `web/scripts/*.ts`, root `package.json` | Add contract checks for new browser/backend boundaries. | Keep checks runnable without live Agora credentials where possible. |

## Invariants

- Browser code calls only `/api/get_config`, `/api/startAgent`, and `/api/stopAgent` for the default recipe flow.
- Next.js owns the browser-facing `/api/*` paths only through rewrites; do not add `web/app/api/**/route.ts` for agent or token logic.
- FastAPI owns token generation, `AGORA_APP_CERTIFICATE`, `GOOGLE_API_KEY`, and agent lifecycle.
- The backend returns one RTC+RTM-capable token from `get_config`; it must be issued for a concrete non-zero UID.
- `LandingPage.tsx` coordinates config fetch, agent start, RTM login, token renewal, and call teardown.
- `ConversationComponent.tsx` owns RTC join, microphone publish, `AgoraVoiceAI` initialization, transcript/state/metrics listeners, and explicit end-call media release.
- The Google API key stays server-side; the Gemini MLLM and its prompt stay in the FastAPI agent configuration.

## Stable Contracts

| Contract | Stable shape |
| -------- | ------------ |
| Required backend env | `AGORA_APP_ID`, `AGORA_APP_CERTIFICATE`, `GOOGLE_API_KEY` |
| Backend port | Pass `PORT` only at launch; the default is `8000`. |
| Required web deploy env | `AGENT_BACKEND_URL` |
| `GET /api/get_config` | Query `channel?`, `uid?`; returns `data.app_id`, `data.token`, `data.uid`, `data.channel_name`, `data.agent_uid`. |
| `POST /api/startAgent` | Body `{ channelName, rtcUid, userUid, model, thinkingLevel?, parameters? }`; `model` must be `gemini-4-live` (the default; 400 otherwise); `thinkingLevel` (`low`, `medium`, `high`; omitted for the model default) returns 400 for any other value; returns `data.agent_id`, `data.channel_name`, `data.status`. |
| `POST /api/stopAgent` | Body `{ agentId }`; returns `{ code: 0, msg: "success" }`. |
| Success envelope | `{ "code": 0, "msg": "success", "data": ... }` where route has data. |
| Verification entry points | `bun run verify:web`, `bun run verify:backend`, `bun run verify:web:proxy`, `bun run verify:local:fastapi`, `bun run verify:local`. |

## Internal / Subject to Change

- Exact visual layout, component composition, Tailwind classes, and asset choices under `web/src/components/`.
- Model IDs, VAD timing, voice IDs, and the greeting/prompt text; update docs and tests when changing them.
- In-memory `Agent._sessions` implementation details; the stable behavior is start by channel/user and stop by returned `agent_id`.
- Verification implementation internals under `web/scripts/`; the stable surface is the root script names and what they assert.
- `agora-agents` SDK behavior beyond the pinned release (`agora-agents==2.16.0` in `server/requirements.txt` and `pyproject.toml`).

## Gemini Live notes

- This recipe targets the Gemini Live model `gemini-4-live` and requires `agora-agents==2.16.0` or newer from PyPI.
- Do not hand-roll the URL, voice, or headers. The SDK sends the Gemini Live body (`advanced_features.enable_mllm: true` with no `mllm.enable`, url `https://generativelanguage.googleapis.com`, voice `Puck`, `parameters.audio_scenario: "default"`) and handles host routing and headers from the model name alone.
- Live translation (`gemini-4-live-translate`) is not part of this recipe; see `agora-gemini-4-live-translate-python`.
- `gemini-4-live` sends `AGENT_GREETING` (`mllm.greeting_message`, spoken first) and `AGENT_INSTRUCTIONS` (`mllm.params.instructions`).
- `gemini-4-live` takes an optional `thinking_level` (`low`, `medium`, `high`), sent as `mllm.params.thinking_level` and omitted when unset (model default).

## Related Progressive Disclosure Docs

- `L1/01_setup.md` — setup, env, and command reference.
- `L1/02_architecture.md` — request flow and component topology.
- `L1/05_workflows.md` — common modification workflows.
- `L1/06_interfaces.md` — route, rewrite, env, and event contracts.
- `L1/L2/from_scratch_bootstrap.md` — implementation map for recreating the Python-backed quickstart recipe.
- `L1/L2/managed_agent_config.md` — full agent config detail.
- `L1/L2/session_lifecycle.md` — RTC/RTM/session orchestration.
