'use client';

import {
  MODELS, THINKING_LEVELS, modelSupportsThinking,
  type DemoModel, type ThinkingLevel,
} from '@/lib/models';

export { DEFAULT_MODEL, type DemoModel, type ThinkingLevel } from '@/lib/models';

export function ModelChoice({
  model, onModelChange, thinkingLevel, onThinkingLevelChange, disabled = false,
}: {
  model: DemoModel;
  onModelChange: (model: DemoModel) => void;
  thinkingLevel: ThinkingLevel | undefined;
  onThinkingLevelChange: (level: ThinkingLevel | undefined) => void;
  disabled?: boolean;
}) {
  return <div className="mt-6 w-full space-y-3 text-left">
    <fieldset className="space-y-2" disabled={disabled}>
      <legend className="text-sm font-medium text-white">Model</legend>
      <div role="radiogroup" aria-label="Model" className="space-y-1.5">
        {MODELS.map(({ id, label }) => <label key={id}
          className={`flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-2 text-sm text-white ${model === id ? 'border-primary bg-[#1a1a1a]' : 'border-[#444] bg-[#101010]'} ${disabled ? 'opacity-60' : ''}`}>
          <input type="radio" name="model" value={id} checked={model === id}
            onChange={() => onModelChange(id)} className="accent-primary" />
          {label}
        </label>)}
      </div>
    </fieldset>
    {modelSupportsThinking(model) ? <div className="space-y-2">
      <label htmlFor="thinking-level" className="text-sm font-medium text-white">Thinking level</label>
      <select id="thinking-level" value={thinkingLevel ?? ''} disabled={disabled}
        onChange={event => onThinkingLevelChange(event.target.value === '' ? undefined : event.target.value as ThinkingLevel)}
        className="w-full rounded-lg border border-[#444] bg-[#101010] px-3 py-2 text-sm text-white disabled:opacity-60">
        <option value="">Default (not sent)</option>
        {THINKING_LEVELS.map(({ level, label }) => <option key={level} value={level}>{label}</option>)}
      </select>
    </div> : null}
  </div>;
}
