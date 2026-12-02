// Models the pre-call picker offers. The server accepts the same ids and
// validates them; keep this list in sync with DEMO_MODELS in server/src/agent.py.
export const MODELS = [
  { id: 'gemini-4-live', label: 'Gemini 4 Live', thinking: true },
  { id: 'models/gemini-3.8-live', label: 'Gemini 3.8 Live', thinking: false },
  { id: 'models/gemini-3.8-live-extended-thinking', label: 'Gemini 3.8 Live Extended Thinking', thinking: true },
] as const

export type DemoModel = (typeof MODELS)[number]['id']

/** The model preselected in the picker. Change it here to change the default. */
export const DEFAULT_MODEL: DemoModel = 'gemini-4-live'

// Thinking levels, sent as mllm.params.thinking_level. Leaving it unset omits
// the param so the model uses its default.
export const THINKING_LEVELS = [
  { level: 'low', label: 'Low' },
  { level: 'medium', label: 'Medium' },
  { level: 'high', label: 'High' },
] as const
export type ThinkingLevel = (typeof THINKING_LEVELS)[number]['level']

export function getModelLabel(model: DemoModel): string {
  return MODELS.find((m) => m.id === model)?.label ?? model
}

/** Plain Gemini 3.8 Live has no thinking level; the server rejects one with 400. */
export function modelSupportsThinking(model: DemoModel): boolean {
  return MODELS.find((m) => m.id === model)?.thinking ?? false
}

/** Options for the start request. Never includes a thinking level for a model without one. */
export function buildStartOptions(model: DemoModel, thinkingLevel: ThinkingLevel | undefined) {
  return {
    model,
    ...(thinkingLevel !== undefined && modelSupportsThinking(model) ? { thinkingLevel } : {}),
  }
}

/** Slider stops: index 0 is Default (no level sent), then each thinking level in order. */
export const THINKING_STOPS = [
  { level: undefined, label: 'Default' },
  ...THINKING_LEVELS,
] as const
