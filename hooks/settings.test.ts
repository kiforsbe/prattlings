import { expect, test } from 'claude-code/testing'

import { withSummaries } from './settings'

test('one line of the settings changes, and nothing else', async () => {
  const raw = '{\r\n  "env": { "A": "1" },\r\n  "model": "opus"\r\n}\r\n'
  const on = withSummaries(raw, true)
  expect(on).toBe('{\r\n  "showThinkingSummaries": true,\r\n  "env": { "A": "1" },\r\n  "model": "opus"\r\n}\r\n')
  expect(withSummaries(on, false)).toBe(on.replace('true', 'false'))
  expect(JSON.parse(withSummaries('{}', true))).toEqual({ showThinkingSummaries: true })
})

test('a broken settings file is left alone', async () => {
  expect(() => withSummaries('{ "a": ', true)).toThrow()
})
