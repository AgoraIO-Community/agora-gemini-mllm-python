import { expect, test } from 'bun:test'

import { buildStartOptions, DEFAULT_MODEL, MODELS, modelSupportsThinking, THINKING_STOPS } from './models'

test('Gemini 4 Live is the default and the first option', () => {
  expect(DEFAULT_MODEL).toBe('gemini-4-live')
  expect(MODELS[0].id as string).toBe(DEFAULT_MODEL)
  expect(MODELS.map((m) => m.label)).toEqual(['Gemini 4 Live', 'Gemini 3.8 Live', 'Gemini 3.8 Extended Thinking'])
  expect(MODELS.map((m) => m.hint)).toEqual([
    'Default · thinking level optional',
    'Previous generation',
    'Previous generation · thinking level optional',
  ])
})

test('only plain 3.8 hides the thinking level', () => {
  expect(modelSupportsThinking('gemini-4-live')).toBe(true)
  expect(modelSupportsThinking('models/gemini-3.8-live')).toBe(false)
  expect(modelSupportsThinking('models/gemini-3.8-live-extended-thinking')).toBe(true)
})

test('plain 3.8 never sends a thinking level', () => {
  for (const level of ['low', 'medium', 'high'] as const) {
    expect(buildStartOptions('models/gemini-3.8-live', level)).toEqual({ model: 'models/gemini-3.8-live' })
  }
})

test('thinking models send the level only when set', () => {
  expect(buildStartOptions('gemini-4-live', undefined)).toEqual({ model: 'gemini-4-live' })
  expect(buildStartOptions('gemini-4-live', 'high')).toEqual({ model: 'gemini-4-live', thinkingLevel: 'high' })
  expect(buildStartOptions('models/gemini-3.8-live-extended-thinking', 'low')).toEqual({
    model: 'models/gemini-3.8-live-extended-thinking',
    thinkingLevel: 'low',
  })
})

test('slider stops are Default (no level) then low, medium, high', () => {
  expect(THINKING_STOPS.map((s) => s.label)).toEqual(['Default', 'Low', 'Medium', 'High'])
  expect(THINKING_STOPS.map((s) => s.level)).toEqual([undefined, 'low', 'medium', 'high'])
})
