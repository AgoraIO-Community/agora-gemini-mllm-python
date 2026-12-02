'use client';

import {
  MODELS, THINKING_STOPS, modelSupportsThinking,
  type DemoModel, type ThinkingLevel,
} from '@/lib/models';
import { cn } from '@/lib/utils';

export { DEFAULT_MODEL, type DemoModel, type ThinkingLevel } from '@/lib/models';

const lastStop = THINKING_STOPS.length - 1;

export function ModelChoice({
  model, onModelChange, thinkingLevel, onThinkingLevelChange, disabled = false,
}: {
  model: DemoModel;
  onModelChange: (model: DemoModel) => void;
  thinkingLevel: ThinkingLevel | undefined;
  onThinkingLevelChange: (level: ThinkingLevel | undefined) => void;
  disabled?: boolean;
}) {
  const stopIndex = Math.max(0, THINKING_STOPS.findIndex(({ level }) => level === thinkingLevel));
  const stopLabel = THINKING_STOPS[stopIndex].label;

  return <div className="mt-6 w-full space-y-5 text-left">
    <fieldset className="space-y-2" disabled={disabled}>
      <legend className="mb-2 text-sm font-medium text-white">Model</legend>
      <div role="radiogroup" aria-label="Model" className="grid grid-cols-3 gap-1 rounded-lg border border-[#444] bg-[#101010] p-1">
        {MODELS.map(({ id, label }) => <label key={id}
          className={cn(
            'flex min-h-[3.25rem] cursor-pointer items-center justify-center rounded-md px-1.5 py-1 text-center text-xs font-medium leading-4 transition-colors',
            'focus-within:ring-2 focus-within:ring-ring focus-within:ring-offset-2 focus-within:ring-offset-[#101010]',
            model === id ? 'bg-primary text-black' : 'text-muted-foreground hover:bg-[#1a1a1a] hover:text-white',
            disabled && 'cursor-not-allowed opacity-60',
          )}>
          <input type="radio" name="model" value={id} checked={model === id}
            onChange={() => onModelChange(id)} className="sr-only" />
          {label}
        </label>)}
      </div>
    </fieldset>
    {modelSupportsThinking(model) ? <div className="space-y-2">
      <div className="flex items-baseline justify-between">
        <label htmlFor="thinking-level" className="text-sm font-medium text-white">Thinking level</label>
        <output htmlFor="thinking-level" className="text-sm font-medium text-primary">{stopLabel}</output>
      </div>
      <div className="relative">
        <div aria-hidden className="pointer-events-none absolute inset-x-0 top-1/2 h-0">
          {THINKING_STOPS.map(({ label }, i) => <span key={label}
            style={{ left: `calc(8px + (100% - 16px) * ${i / lastStop})` }}
            className={cn('absolute h-2 w-2 -translate-x-1/2 -translate-y-1/2 rounded-full border border-[#444]', i <= stopIndex ? 'border-primary bg-primary' : 'bg-[#101010]')} />)}
        </div>
        <input id="thinking-level" type="range" min={0} max={lastStop} step={1}
          value={stopIndex} disabled={disabled}
          aria-valuetext={stopLabel}
          onChange={event => onThinkingLevelChange(THINKING_STOPS[Number(event.target.value)].level)}
          className="step-slider" />
      </div>
      <div aria-hidden className="relative h-4 text-xs text-muted-foreground">
        {THINKING_STOPS.map(({ label }, i) => <span key={label}
          style={i === 0 ? { left: 0 } : i === lastStop ? { right: 0 } : { left: `calc(8px + (100% - 16px) * ${i / lastStop})` }}
          className={cn('absolute whitespace-nowrap', i > 0 && i < lastStop && '-translate-x-1/2', i === stopIndex && 'font-medium text-white')}>{label}</span>)}
      </div>
    </div> : null}
  </div>;
}
