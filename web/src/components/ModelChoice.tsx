'use client';

// This recipe is conversational only and always uses gemini-4-live (Gemini Live).
// Live translation has its own quickstart:
// agora-gemini-4-live-translate-python.
export const DEMO_MODEL = 'gemini-4-live' as const;
export type DemoModel = typeof DEMO_MODEL;
export const MODEL_LABEL = 'Gemini 4 Live';

// gemini-4-live thinking levels, sent as mllm.params.thinking_level. Leaving
// it unset omits the param so the model uses its default.
export const THINKING_LEVELS = [
  { level: 'low', label: 'Low' },
  { level: 'medium', label: 'Medium' },
  { level: 'high', label: 'High' },
] as const;
export type ThinkingLevel = (typeof THINKING_LEVELS)[number]['level'];

export function ModelChoice({
  thinkingLevel, onThinkingLevelChange, disabled = false,
}: {
  thinkingLevel: ThinkingLevel | undefined;
  onThinkingLevelChange: (level: ThinkingLevel | undefined) => void;
  disabled?: boolean;
}) {
  return <div className="mt-6 w-full space-y-2 text-left">
    <p className="text-sm font-medium text-white">{MODEL_LABEL}</p>
    <p className="text-xs text-muted-foreground">Voice assistant that greets you first. Pick a thinking level to trade latency for reasoning.</p>
    <label htmlFor="thinking-level" className="text-sm font-medium text-white">Thinking level</label>
    <select id="thinking-level" value={thinkingLevel ?? ''} disabled={disabled}
      onChange={event => onThinkingLevelChange(event.target.value === '' ? undefined : event.target.value as ThinkingLevel)}
      className="w-full rounded-lg border border-[#444] bg-[#101010] px-3 py-2 text-sm text-white disabled:opacity-60">
      <option value="">Default (not sent)</option>
      {THINKING_LEVELS.map(({ level, label }) => <option key={level} value={level}>{label}</option>)}
    </select>
  </div>;
}
