import { expect, test } from 'claude-code/testing'

import { clean, closingQuestion, splitFirst, withoutSummary } from './text'

test('code, tables, links and paths are not read out', async () => {
  const said = clean(
    '## Done\n\nI fixed **two** bugs in [app.ts](src/app.ts:4) and `src/a/b.ts`.\n\n```js\nboom()\n```\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n- See https://x.dev/y\n- Use `af_heart`',
  )
  expect(said).toBe('Done.\nI fixed two bugs in app.ts and that file.\nSee a link.\nUse af heart.')
})

test('a code block that is still arriving is left out', async () => {
  expect(clean('Here it is.\n```js\nconst a = 1\nconst b')).toBe('Here it is.')
})

test('numbers and abbreviations do not end a sentence', async () => {
  expect(splitFirst('It took 3.5 seconds, e.g. on Windows. Then it ran.').first).toBe(
    'It took 3.5 seconds, e.g. on Windows.',
  )
  expect(splitFirst('It is still').isWhole).toBe(false)
})

test('the closing question is found', async () => {
  expect(closingQuestion('All done.\nIt works. Want me to ship it?')).toBe('Want me to ship it?')
  expect(closingQuestion('Why? Because.')).toBe('')
})

test('without a summary, a long reply gives its first sentence and its question', async () => {
  const long = `It works now. ${'More detail here. '.repeat(40)}\n\nWant me to ship it?`
  expect(withoutSummary(long)).toBe('It works now.\nWant me to ship it?')
  expect(withoutSummary('Short and done.')).toBe('Short and done.')
})
