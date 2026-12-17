// Models the pre-call dropdown offers. The server accepts the same ids and
// validates them; keep this list in sync with DEMO_MODELS in server/src/agent.py.
export const MODELS = [
  { id: 'models/gemini-live-duplex-1', label: 'Gemini Live Duplex 1', hint: 'Default · English only · thinking level optional', thinking: true },
  { id: 'models/gemini-live-1', label: 'Gemini Live 1', hint: 'Thinking level optional', thinking: true },
  { id: 'gemini-4-live', label: 'Gemini 4 Live', hint: 'Thinking level optional', thinking: true },
  { id: 'models/gemini-3.8-live', label: 'Gemini 3.8 Live', hint: 'Previous generation', thinking: false },
  { id: 'models/gemini-3.8-live-extended-thinking', label: 'Gemini 3.8 Extended Thinking', hint: 'Previous generation · thinking level optional', thinking: true },
] as const

export type DemoModel = (typeof MODELS)[number]['id']

/** The model preselected in the dropdown. Change it here to change the default. */
export const DEFAULT_MODEL: DemoModel = 'models/gemini-live-duplex-1'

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
