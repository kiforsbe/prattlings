import { expect, test } from 'claude-code/testing'

import { isSelected } from './layout'

const report = (on_screen: boolean, ...panes: object[]) =>
  JSON.stringify({ main_window: { tab: 'code', panes }, this_session: { on_screen } })

test('the open session is selected, another is not', async () => {
  expect(isSelected(report(true, { is_this_session: true, focused: true }))).toBe(true)
  expect(isSelected(report(false, { session_id: 'other', focused: true }))).toBe(false)
})

test('in a split view, only the pane in use is selected', async () => {
  const other = { session_id: 'other', focused: true }
  expect(isSelected(report(true, { is_this_session: true, focused: false }, other))).toBe(false)
})

test('a session in its own window is selected', async () => {
  expect(isSelected(report(true, { session_id: 'other', focused: true }))).toBe(true)
})

test('an answer that is no layout says nothing', async () => {
  expect(isSelected('no such tool')).toBeUndefined()
  expect(isSelected('{}')).toBeUndefined()
  expect(isSelected('null')).toBeUndefined()
})
