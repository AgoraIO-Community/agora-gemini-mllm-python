'use client';

import {
  MODELS, THINKING_STOPS, modelSupportsThinking,
  type DemoModel, type ThinkingLevel,
} from '@/lib/models';
import { cn } from '@/lib/utils';
import { ModelSelect } from './ModelSelect';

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

  return <div className="w-full space-y-5 text-left">
    <ModelSelect label="Model" options={MODELS} value={model} onChange={onModelChange} disabled={disabled} />
    {modelSupportsThinking(model) ? <div className="space-y-2">
      <div className="flex items-baseline justify-between">
        <label htmlFor="thinking-level" className="text-sm font-medium text-white">Thinking level</label>
        <output htmlFor="thinking-level" className="text-sm font-medium text-primary">{stopLabel}</output>
      </div>
      <div className="relative">
        <input id="thinking-level" type="range" min={0} max={lastStop} step={1}
          value={stopIndex} disabled={disabled}
          aria-valuetext={stopLabel}
          onChange={event => onThinkingLevelChange(THINKING_STOPS[Number(event.target.value)].level)}
          style={{ ['--slider-fill' as string]: `${(stopIndex / lastStop) * 100}%` }}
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
