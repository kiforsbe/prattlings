import { expect, mock, test } from 'claude-code/testing'
import type { On } from 'claude-code'
import type { Engine } from 'claude-code/testing'

const LONG = `It works now. ${'More detail here. '.repeat(40)}`

const PANEL = { plugin: 'prattlings', component: 'Pane', requestId: 'prattlings-settings', props: { title: 'Prattlings' } }

/** Stands for the engine: a model reply, Haiku, and the speech program. */
const world = (
  on: On,
  { answer = LONG, haiku = 'All fixed. Want me to ship it?', tools = 0, isMuted = false, avatar = 'none', ownAvatars = {} as Record<string, string>, isOpen = true as boolean | undefined, window = 'front', presence = 'critical', aloud = 'off', hasHaiku = true, hasReasons = true, thinking = '', canOpen = true } = {},
) => {
  const seen = { clock: undefined as unknown as ReturnType<typeof mock.clock>, box: '' as string | undefined, submitted: [] as string[], asUser: undefined as boolean | undefined, tell: (_: object) => {}, opened: undefined as undefined | { voice?: string; quiet: boolean; confirm?: number; listens?: boolean }, models: [] as string[], room: 0, files: {} as Record<string, string>, isOpen: false, added: [] as string[], doing: [] as string[], settings: '{\n  "model": "opus"\n}\n', asked: 0, systems: [] as string[], prompt: '', sent: [] as { cmd: string; text?: string; voice?: string; mood?: string; avatar?: string; kind?: string }[] }
  const clock = (seen.clock = mock.clock(on))
  mock.store(on, { controls: { isMuted, aloud, presence, hasHaiku, hasReasons, avatar }, avatars: ownAvatars })
  on('session.id', () => ({ value: 's1' }))
  on('session.cwd', () => ({ value: 'C:/repos/demo' }))
  mock.env(on, { USERPROFILE: 'C:/Users/me' })
  on('tool.call', () => ({ result: {} }))
  on('settings.read', () => ({ value: {} }) as never)
  on('fs.list', (_, e) => {
    if (!String(e.path).replaceAll('\\', '/').includes('/mod/avatars')) throw new Error('no such folder')
    return { value: ['robot', 'owl', 'broken', ...seen.added].map(name => ({ name, kind: 'dir', size: 0, mtimeMs: 0, isLink: false })) } as never
  })
  on('fs.read', (_, e) => {
    const path = String(e.path).replaceAll('\\', '/')
    if (path.endsWith('/host.json') && seen.files.host) return { value: seen.files.host } as never
    if (path.endsWith('/host/host.py')) return { value: 'PROTOCOL = 1\nBUILD = 7  # raise it\n' } as never
    if (path.includes('broken')) return { value: '{ "format": 9 }' } as never
    const kept = /choices\/(all|s1)\.json$/.exec(path)?.[1]
    if (kept) {
      if (!seen.files[kept]) throw new Error('no such file')
      return { value: seen.files[kept] } as never
    }
    if (path.includes('drawn-twice')) return { value: '{ "format": 1, "name": "Me", "style": "plush", "styles": { "anime": {}, "../x": {} } }' } as never
    if (path.includes('person')) return { value: '{ "format": 1, "name": "Me", "person": true, "style": "plush", "styles": { "anime": {} } }' } as never
    if (path.includes('new')) return { value: '{ "format": 1, "name": "Newcomer" }' } as never
    if (path.includes('robot')) return { value: '{ "format": 1, "name": "Robot", "voice": "bleep", "bleep": { "pitch": 172 }, "manner": "MANNER OF robot", "human": "am_puck", "mumble": "Beep-speak", "lines": { "voice": [{ "say": "Testing." }], "permission": [{ "say": "Beep, permission?" }, 7] } }' } as never
    if (path.includes('owl')) return { value: '{ "format": 1, "name": "Owl", "voice": "bf_emma", "manner": "MANNER OF owl", "examples": [{ "claude": "It rains.", "says": "One gathers it rains." }, { "claude": 5 }], "lines": { "start": [{ "say": "Hoo.", "mood": "curious" }], "aside": [{ "say": "Hm." }], "answer": [{ "say": "My findings." }], "hello": [{ "say": "Hello from owl.", "mood": "proud" }] } }' } as never
    return { value: seen.settings } as never
  })
  on('fs.write', (_, e) => {
    const written = e as unknown as { path: string; content?: unknown; data?: unknown; text?: unknown }
    const text = String(written.content ?? written.data ?? written.text)
    if (!written.path.endsWith('settings.json')) throw new Error('only the host writes its files')
    seen.settings = text
    return { value: undefined } as never
  })
  on('ui.toast', () => ({ value: undefined }))
  on('ui.panes', () => ({ value: seen.isOpen ? [{ id: PANEL.requestId, title: '', isShown: true, isFocused: true, isPlaced: true }] : [] }) as never)
  on('ui.open', () => {
    seen.isOpen = true
    return { value: { isPlaced: true } } as never
  })
  on('ui.close', () => {
    seen.isOpen = false
    return { value: undefined } as never
  })
  on('ui.log', () => ({ value: undefined }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('prompt.submit', (_, e) => {
    seen.submitted.push(e.text)
    if (e.origin?.kind === 'plugin') seen.asUser = e.origin.asUser
    return { text: e.text }
  })
  on('process.hookEnv', () => ({ value: { CLAUDE_PLUGIN_ROOT: 'C:/mod' } }))
  on('process.open', () => {
    if (!canOpen) throw new Error('no such program')
    return { value: { pid: 1 } }
  })
  on('mcp.call', () => {
    if (isOpen === undefined) throw new Error('no such server')
    const text = JSON.stringify({ this_session: { on_screen: isOpen } })
    return { value: { content: [{ type: 'text', text }] } } as never
  })
  on('process.run', () => {
    return ({ value: { exitCode: 0, stdout: `${window}\r\n`, stderr: '' } }) as never
  })
  const events: object[] = []
  let isAwaited = () => {}
  seen.tell = event => {
    events.push(event)
    isAwaited()
  }
  on('process.read', async () => {
    if (events.length === 0) await new Promise<void>(resolve => (isAwaited = resolve))
    return { value: { stream: 'stdout', text: `${JSON.stringify(events.shift())}\n` } } as never
  })
  on('prompt.read', () => ({ value: { text: seen.box ?? '', cursor: 0 } }))
  on('prompt.fill', (_, e) => {
    if (seen.box === undefined) return { isFilled: false, refusal: 'no_composer', text: '', cursor: 0 } as never
    seen.box += e.text
    return { isFilled: true, text: seen.box, cursor: 0 } as never
  })
  on('session.end', (_, e) => ({ sessionId: e.sessionId }) as never)
  on('process.send', (_, e) => {
    for (const line of e.text.trim().split('\n')) {
      const { session, label, id, ...message } = JSON.parse(line)
      if (message.cmd === 'log') continue
      if (session !== 's1') throw new Error('for which session?')
      if (message.cmd === 'open') seen.opened = message
      if (message.cmd === 'choose' || message.cmd === 'reset') {
        const { cmd, scope, voice, style, of, ...change } = message
        const name = scope === 'all' ? 'all' : 's1'
        const before = JSON.parse(seen.files[name] ?? '{}')
        if (of && voice !== undefined) change.voices = { ...before.voices, [of]: voice }
        if (of && style !== undefined) change.styles = { ...before.styles, [of]: style }
        seen.files[name] = JSON.stringify(cmd === 'reset' ? {} : { ...before, ...change })
        seen.tell({ ev: 'settings', id })
      }
      const chosen = { avatar: 'none', ...JSON.parse(seen.files.all ?? '{}'), ...JSON.parse(seen.files.s1 ?? '{}') }
      if (message.cmd === 'state' && !/^(none|voice:.*)$/.test(chosen.avatar)) seen.doing.push(message.doing)
      if (message.cmd === 'close') seen.opened = undefined
      if (message.cmd === 'stop') seen.sent.push(message)
      // The host speaks as the session was opened, so that has to come first.
      if (message.cmd === 'say') seen.sent.push({ voice: seen.opened?.voice, ...chosen, ...message })
    }
    return { value: undefined }
  })
  on('model.complete', (_, e) => {
    seen.asked += 1
    seen.prompt = e.prompt
    seen.systems.push(String(e.system))
    seen.models.push(e.model)
    seen.room = e.maxTokens ?? 0
    if (e.model.includes('fable')) return { value: { isAnswered: false, reason: 'api-error', status: 404, usage: {} } as never }
    if (haiku === 'FAIL') return { value: { isAnswered: false, reason: 'aborted', usage: {} } as never }
    return { value: { isAnswered: true, text: haiku, usage: {} } as never }
  })
  on('turn.step', async function* (_, e) {
    await clock.advance(7000)
    if (thinking) yield { kind: 'thinking', index: 0, text: thinking }
    yield { kind: 'text', index: 0, text: answer }
    if (tools) yield { kind: 'tool', index: 1, id: 't', name: 'Bash' }
    return {
      turnId: e.turnId,
      index: e.index,
      answer,
      toolUses: Array.from({ length: tools }, () => ({ id: 't', name: 'Bash', input: {} })) as never,
      stopReason: tools ? 'tool_use' : 'end_turn',
      usage: null,
    }
  })
  return seen
}

/** The plugin's setting that brings the thinking features back. */
const WITH_THINKING = { options: { thinkingFeatures: true } }

const STEP = { turnId: 't1', index: 0, model: 'opus', messageCount: 1 }

/** Lets the mod's unawaited work finish: each call is a round trip through the engine. */
const settle = async ($: Engine) => {
  for (let i = 0; i < 80; i++) await $.tool.call({ tool: 'Bash', command: 'true' })
}

const run = async ($: Engine, more = {}) => {
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  await $.prompt.submit({ text: 'please fix it' } as never)
  const stream = $.turn.step({ ...STEP, ...more } as never)
  let shown = ''
  for await (const chunk of stream) if (chunk.kind === 'text') shown += chunk.text
  await settle($)
  return shown
}

const said = (seen: ReturnType<typeof world>) => seen.sent.filter(m => m.cmd === 'say').map(m => m.text)

test('an answer goes through one Haiku call, and its words are spoken', async ($, on) => {
  const seen = world(on)
  expect(await run($)).toBe(LONG)
  expect(seen.asked).toBe(1)
  expect(seen.prompt).toContain('please fix it')
  expect(said(seen)).toEqual(['All fixed.', 'Want me to ship it?'])
})

test('Haiku can decide to stay silent', async ($, on) => {
  const seen = world(on, { haiku: 'SILENT' })
  await run($)
  expect(seen.asked).toBe(1)
  expect(said(seen)).toEqual([])
})

test('the first line to the person is spoken as written, without Haiku; later notes are not', async ($, on) => {
  const seen = world(on, { tools: 1, answer: 'I will check both sources.' })
  await run($)
  expect(said(seen)).toEqual(['I will check both sources.'])
  for await (const _ of $.turn.step({ ...STEP, index: 1 } as never)) void _
  await settle($)
  expect(seen.asked).toBe(0)
  expect(said(seen)).toEqual(['I will check both sources.'])
})

test('subagents are not spoken', async ($, on) => {
  const seen = world(on)
  await run($, { agentId: 'a1' })
  expect(seen.asked).toBe(0)
})

test('muted means no Haiku call, no speech program and no sound', async ($, on) => {
  const seen = world(on, { isMuted: true })
  await run($)
  expect(seen.asked).toBe(0)
  expect(seen.sent).toEqual([])
})

test('a session that is off still replaces a host from before an update', async ($, on) => {
  const seen = world(on, { isMuted: true })
  for (const [build, isReplaced] of [[7, false], [6, true]] as const) {
    seen.files.host = JSON.stringify({ build })
    await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
    await settle($)
    expect(seen.opened?.quiet).toBe(isReplaced ? true : undefined)
  }
})

test('when Haiku fails, the first sentence is still spoken', async ($, on) => {
  const seen = world(on, { haiku: 'FAIL' })
  await run($)
  expect(said(seen)).toEqual(['It works now.'])
})

test('a missing speech program leaves the reply intact', async ($, on) => {
  const seen = world(on, { canOpen: false })
  expect(await run($)).toBe(LONG)
  expect(seen.sent).toEqual([])
})

test('a new message stops the voice', async ($, on) => {
  const seen = world(on)
  await run($)
  await $.prompt.submit({ text: 'wait' } as never)
  await settle($)
  expect(seen.sent.at(-1)?.cmd).toBe('stop')
})

test('the menus mute, and an avatar brings its own voice', async ($, on) => {
  const seen = world(on)
  await run($)
  expect(seen.sent.at(-1)).toMatchObject({ voice: 'af_heart' })
  for (const surface of ['desktop', 'terminal'] as const) {
    const ui = await $.ui.mount({ plugin: 'prattlings', surface, component: 'AbovePrompt', props: {} } as never)
    await ui.select({ key: 'avatar', value: 'owl' })
    await ui.press({ key: 'read' })
    expect(seen.sent.at(-1)).toMatchObject({ cmd: 'say', avatar: 'owl' })
    await ui.select({ key: 'mode', value: 'off' })
    expect(await ui.find({ key: 'read' })).toBeUndefined()
    const picked = async (key: string) => (await ui.find({ key }))?.props.value
    expect([await picked('avatar'), seen.opened?.quiet]).toEqual(['off', true]) // the host lets the avatar go too
    await ui.select({ key: 'mode', value: 'haiku' })
    expect([await picked('avatar'), seen.opened?.quiet]).toEqual(['owl', false])
    await ui.select({ key: 'avatar', value: 'off' })
    expect([await picked('mode'), await picked('avatar'), seen.opened?.quiet]).toEqual(['off', 'off', true])
    await ui.select({ key: 'avatar', value: 'owl' })
    expect([await picked('mode'), await picked('avatar'), seen.opened?.quiet]).toEqual(['haiku', 'owl', false])
    await ui.select({ key: 'avatar', value: 'voice:bm_george' })
    expect(seen.sent.at(-1)).toMatchObject({ cmd: 'say', avatar: 'voice:bm_george' })
    await ui.unmount()
  }
})

const THOUGHT = 'The path is too long for Windows, so I should try a shorter one. '.repeat(6)

test('the thinking goes to Haiku along with the answer', WITH_THINKING, async ($, on) => {
  const seen = world(on, { thinking: THOUGHT })
  await run($)
  expect(seen.asked).toBe(1)
  expect(seen.prompt).toContain('<claude_thinking>')
  expect(seen.prompt).toContain('too long for Windows')
})

test('thinking aloud is off unless asked for', WITH_THINKING, async ($, on) => {
  const seen = world(on, { thinking: THOUGHT, tools: 1 })
  await run($)
  expect(seen.asked).toBe(0)
})

test('thinking aloud: one thought per interval, worded by Haiku', WITH_THINKING, async ($, on) => {
  const seen = world(on, { thinking: THOUGHT, tools: 1, aloud: 'haiku', haiku: 'I think the path is too long.' })
  expect(await run($)).toBe(LONG)
  expect(seen.asked).toBe(1)
  expect(seen.systems[0]).toContain('internal dialogue')
  expect(said(seen)).toContain('I think the path is too long.')
})

/** A turn of notes: the first line, then one more between steps. */
const twoNotes = async ($: Engine, seen: ReturnType<typeof world>) => {
  await run($)
  const first = said(seen).length
  for await (const _ of $.turn.step({ ...STEP, index: 1 } as never)) void _
  await settle($)
  return said(seen).slice(first)
}

test('every note: all lines between steps are spoken as written, without Haiku', async ($, on) => {
  const seen = world(on, { tools: 1, aloud: 'every' })
  expect((await twoNotes($, seen)).join(' ')).toBe(LONG.trim())
  expect(said(seen)[0]).toBe(LONG.trim())
  expect(seen.asked).toBe(0)
})

test('every note: a line that arrives as thinking is spoken too, but not with an answer', async ($, on) => {
  const seen = world(on, { tools: 1, aloud: 'every', answer: '', thinking: 'Activity looks modest tonight.' })
  await run($)
  expect(said(seen)).toEqual(['Activity looks modest tonight.'])
  expect(seen.asked).toBe(0)
})

test('thinking before an answer is not read out as a note', async ($, on) => {
  const seen = world(on, { aloud: 'every', thinking: 'Activity looks modest tonight.' })
  await run($)
  expect(said(seen)).toEqual(['All fixed.', 'Want me to ship it?'])
})

test('Haiku picks: a note is judged, and spoken in its words', async ($, on) => {
  const seen = world(on, { tools: 1, aloud: 'haiku', haiku: 'I found the cause.' })
  expect(await twoNotes($, seen)).toEqual(['I found the cause.'])
  expect(seen.asked).toBe(1)
  expect(seen.systems[0]).toContain('internal dialogue')
})

test('Haiku picks: a note can stay internal', async ($, on) => {
  const seen = world(on, { tools: 1, aloud: 'haiku', haiku: 'SILENT' })
  expect(await twoNotes($, seen)).toEqual([])
  expect(seen.asked).toBe(1)
})

test('voice only: Haiku is never called, and is not offered for notes', async ($, on) => {
  const seen = world(on, { tools: 1, aloud: 'haiku', hasHaiku: false })
  expect(await twoNotes($, seen)).toEqual([])
  expect(seen.asked).toBe(0)
  const ui = await $.ui.mount({ ...PANEL, surface: 'desktop' } as never)
  const values = ((await ui.find({ key: 'aloud' }))?.props.options as { value: string }[]).map(({ value }) => value)
  expect(values).toEqual(['off', 'every'])
  await ui.unmount()
})

test('a subagent does not think aloud', WITH_THINKING, async ($, on) => {
  const seen = world(on, { thinking: THOUGHT, tools: 1, aloud: 'haiku' })
  await run($, { agentId: 'a1' })
  expect(seen.asked).toBe(0)
})

for (const off of [{ isMuted: true }, { hasHaiku: false }]) {
  test(`no Haiku call of any kind with ${JSON.stringify(off)}`, WITH_THINKING, async ($, on) => {
    const seen = world(on, { thinking: THOUGHT, aloud: 'haiku', ...off })
    await run($)
    expect(seen.asked).toBe(0)
    expect(said(seen)).toEqual('isMuted' in off ? [] : ['It works now.'])
  })
}

test('with reasons off, the thinking is not sent', WITH_THINKING, async ($, on) => {
  const seen = world(on, { thinking: THOUGHT, hasReasons: false })
  await run($)
  expect(seen.asked).toBe(1)
  expect(seen.prompt).not.toContain('claude_thinking')
})

test('turning Haiku off hides what depends on it', WITH_THINKING, async ($, on) => {
  world(on)
  await run($)
  const ui = await $.ui.mount({ ...PANEL, surface: 'desktop' } as never)
  await ui.press({ key: 'reasons' })
  expect((await ui.find({ key: 'reasons' }))?.text).toBe('Reasons: off')
  await ui.select({ key: 'mode', value: 'voice' })
  expect(await ui.find({ key: 'reasons' })).toBeUndefined()
  await ui.unmount()
})

test('the thinking features are hidden and off by default, even if left on before', async ($, on) => {
  const seen = world(on, { thinking: THOUGHT, aloud: 'haiku', hasReasons: true })
  await run($)
  expect(seen.asked).toBe(1)
  expect(seen.systems[0]).not.toContain('internal dialogue')
  expect(seen.prompt).not.toContain('claude_thinking')
  const ui = await $.ui.mount({ ...PANEL, surface: 'desktop' } as never)
  for (const key of ['mode', 'aloud', 'avatar']) expect(await ui.find({ key })).toBeDefined()
  for (const key of ['reasons', 'summaries']) expect(await ui.find({ key })).toBeUndefined()
  await ui.unmount()
})

test('the thinking text button changes that one setting, both ways', WITH_THINKING, async ($, on) => {
  const seen = world(on)
  await run($)
  const ui = await $.ui.mount({ ...PANEL, surface: 'desktop' } as never)
  await ui.press({ key: 'summaries' })
  expect(JSON.parse(seen.settings)).toEqual({ model: 'opus', showThinkingSummaries: true })
  await ui.press({ key: 'summaries' })
  expect(JSON.parse(seen.settings)).toEqual({ model: 'opus', showThinkingSummaries: false })
  await ui.unmount()
})

test('the row: menus first and in order, then read it all', async ($, on) => {
  const seen = world(on)
  await run($)
  for (const surface of ['desktop', 'terminal'] as const) {
    const ui = await $.ui.mount({ plugin: 'prattlings', surface, component: 'AbovePrompt', props: {} } as never)
    const labels = []
    for (const key of ['mode', 'avatar', 'settings']) labels.push((await ui.find({ key }))?.props.label)
    expect(labels).toEqual(['Replies', 'Claude', 'Settings'])
    for (const key of ['aloud', 'presence', 'default']) expect(await ui.find({ key })).toBeUndefined()
    const button = await ui.find({ key: 'read' })
    expect(button?.text).toBe('Read all')
    expect(button?.props.label).toBe('Read all')
    await ui.press({ key: 'read' })
    expect(said(seen).at(-1)).toBe(LONG.trim())
    await ui.unmount()
  }
})

const EXTRA = 'is this critical for them to know now?'

for (const window of ['front', 'visible']) test(`${window}: Haiku is not asked whether it is critical`, async ($, on) => {
  const seen = world(on, { window })
  await run($)
  expect(seen.systems[0]).not.toContain(EXTRA)
  expect(said(seen)).toEqual(['All fixed.', 'Want me to ship it?'])
})

for (const window of ['background', 'minimized']) {
  test(`${window}: Haiku is also asked whether it is critical`, async ($, on) => {
    const seen = world(on, { window })
    await run($)
    expect(seen.asked).toBe(1)
    expect(seen.systems[0]).toContain(EXTRA)
  })
}

test('in the background, unjudged notes are not spoken, and judged ones get the same question', async ($, on) => {
  const every = world(on, { window: 'background', tools: 1, aloud: 'every' })
  await run($)
  expect(said(every)).toEqual([])
})

test('in the background, Haiku judges notes with the extra question', async ($, on) => {
  const seen = world(on, { window: 'background', tools: 1, aloud: 'haiku', haiku: 'It failed.' })
  expect(await twoNotes($, seen)).toEqual(['It failed.'])
  expect(seen.systems[0]).toContain(EXTRA)
})

for (const [presence, window, isSpoken] of [
  ['always', 'background', true],
  ['background', 'background', true],
  ['background', 'front', false],
  ['front', 'front', true],
  ['front', 'visible', true],
  ['background', 'visible', false],
  ['front', 'minimized', false],
] as const) {
  test(`choice "${presence}", window ${window}: ${isSpoken ? 'speaks' : 'silent, and no Haiku call'}`, async ($, on) => {
    const seen = world(on, { presence, window })
    await run($)
    expect(seen.asked).toBe(isSpoken ? 1 : 0)
    expect(said(seen).length > 0).toBe(isSpoken)
    expect(seen.systems.join()).not.toContain(EXTRA)
  })
}

test('a question to the person is spoken in the background without asking Haiku', async ($, on) => {
  const seen = world(on, { window: 'background' })
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  await $.tool.call({ tool: 'AskUserQuestion', questions: [{ question: 'Which one?', header: 'Pick', options: [], multiSelect: false }] } as never)
  await settle($)
  expect(said(seen)).toEqual(['Which one?'])
  expect(seen.asked).toBe(0)
})

test('another session is open: only what Haiku finds critical, even with the window in front', async ($, on) => {
  const seen = world(on, { isOpen: false })
  await run($)
  expect(seen.asked).toBe(1)
  expect(seen.systems[0]).toContain(EXTRA)
})

test('another session is open: unjudged notes are not spoken', async ($, on) => {
  const seen = world(on, { isOpen: false, tools: 1, aloud: 'every' })
  await run($)
  expect(said(seen)).toEqual([])
})

for (const [presence, isSpoken] of [['always', true], ['background', true], ['front', false]] as const) {
  test(`another session is open, choice "${presence}": ${isSpoken ? 'speaks' : 'silent'}`, async ($, on) => {
    const seen = world(on, { isOpen: false, presence })
    await run($)
    expect(said(seen).length > 0).toBe(isSpoken)
  })
}

test('when the app does not say which session is open, the voice speaks as if it were this one', async ($, on) => {
  const seen = world(on, { isOpen: undefined })
  await run($)
  expect(said(seen)).toEqual(['All fixed.', 'Want me to ship it?'])
})

test('with an avatar, Haiku also picks a feeling for each sentence, which is not spoken', async ($, on) => {
  const seen = world(on, { avatar: 'robot', haiku: '[happy] All fixed. [curious] Want me to ship it?' })
  await run($)
  expect(seen.asked).toBe(1)
  expect(seen.systems[0]).toContain('[surprised]')
  expect(seen.sent.filter(m => m.cmd === 'say').map(m => [m.text, m.mood, m.avatar])).toEqual([
    ['All fixed.', 'happy', 'robot'],
    ['Want me to ship it?', 'curious', 'robot'],
  ])
})

test('without an avatar, Haiku is not asked for feelings and no head is started', async ($, on) => {
  const seen = world(on)
  await run($)
  expect(seen.systems[0]).not.toContain('[surprised]')
  expect(seen.doing).toEqual([])
})

test('an unknown feeling is dropped, and a silent reply stays silent', async ($, on) => {
  const seen = world(on, { avatar: 'robot', haiku: '[furious] It broke.' })
  await run($)
  expect(seen.sent.filter(m => m.cmd === 'say').map(m => [m.text, m.mood])).toEqual([['It broke.', undefined]])
})

test('silence with an avatar', async ($, on) => {
  const seen = world(on, { avatar: 'robot', haiku: 'SILENT' })
  await run($)
  expect(said(seen)).toEqual([])
})

test('the head follows the work', async ($, on) => {
  const seen = world(on, { avatar: 'robot' })
  await run($)
  expect(seen.doing).toEqual(['hello', 'working', 'idle'])
})

test('a session keeps its own avatar, whatever new sessions start with', async ($, on) => {
  const seen = world(on, { avatar: 'robot', ownAvatars: { s1: 'owl', s2: 'none' } })
  await run($)
  expect(seen.sent.at(-1)?.avatar).toBe('owl')
  const ui = await $.ui.mount({ plugin: 'prattlings', surface: 'desktop', component: 'AbovePrompt', props: {} } as never)
  const options = (await ui.find({ key: 'avatar' }))?.props.options as { label: string }[]
  expect(options.map(({ label }) => label)).toEqual(expect.arrayContaining(['Robot', 'Owl', 'Voice: Heart US', 'Voice: Bleep']))
  await ui.unmount()
})

test('an avatar speaks in his own manner, and says hello in his own words', async ($, on) => {
  const seen = world(on, { avatar: 'robot' })
  await run($)
  expect(seen.systems[0]).toContain('MANNER OF robot')
  const ui = await $.ui.mount({ plugin: 'prattlings', surface: 'desktop', component: 'AbovePrompt', props: {} } as never)
  await ui.select({ key: 'avatar', value: 'owl' })
  await settle($)
  expect(seen.sent.at(-1)).toMatchObject({ text: 'Hello from owl.', mood: 'proud' })
  await ui.unmount()
})

test('an avatar chosen for new sessions in his own menu is used', async ($, on) => {
  const seen = world(on, { avatar: 'robot' })
  seen.files.all = '{"avatar":"owl"}'
  await run($)
  expect(seen.sent.at(-1)?.avatar).toBe('owl')
})

test('the settings button opens the panel, and closes it', async ($, on) => {
  const seen = world(on)
  await run($)
  const ui = await $.ui.mount({ plugin: 'prattlings', surface: 'desktop', component: 'AbovePrompt', props: {} } as never)
  await ui.press({ key: 'settings' })
  expect(seen.isOpen).toBe(true)
  await ui.press({ key: 'settings' })
  expect(seen.isOpen).toBe(false)
  await ui.unmount()
})

test('an avatar drawn in several styles offers them in the panel, and no other does', async ($, on) => {
  const seen = world(on, { avatar: 'robot' })
  seen.added.push('drawn-twice')
  await run($)
  const ui = await $.ui.mount({ ...PANEL, surface: 'desktop' } as never)
  expect(await ui.find({ key: 'style' })).toBeUndefined()
  await ui.select({ key: 'avatar', value: 'drawn-twice' })
  const style = async () => (await ui.find({ key: 'style' }))?.props as { value: string; options: { label: string }[] }
  expect((await style()).options.map(({ label }) => label)).toEqual(['Plush', 'Anime'])
  expect((await style()).value).toBe('plush')
  await ui.select({ key: 'style', value: 'anime' })
  expect(JSON.parse(seen.files.s1!).styles).toEqual({ 'drawn-twice': 'anime' })
  expect((await style()).value).toBe('anime')
  await ui.unmount()
})

test("the person's own avatar is chosen under You, and is none of Claude's", async ($, on) => {
  const seen = world(on, { avatar: 'robot' })
  seen.added.push('person')
  await run($)
  const ui = await $.ui.mount({ ...PANEL, surface: 'desktop' } as never)
  const props = async (key: string) => (await ui.find({ key }))?.props as { value: string; options: { value: string }[] }
  expect((await props('avatar')).options.map(({ value }) => value)).not.toContain('person')
  expect((await props('you')).value).toBe('person') // the first there is, until something is chosen
  await ui.select({ key: 'your-style', value: 'anime' })
  expect(JSON.parse(seen.files.all!).styles).toEqual({ person: 'anime' })
  expect((await props('comes')).value).toBe('speaking')
  await ui.select({ key: 'comes', value: 'always' })
  expect([(await props('comes')).value, JSON.parse(seen.files.all!).comes]).toEqual(['always', 'always'])
  await ui.select({ key: 'table', value: 'podcast' })
  expect([(await props('table')).value, JSON.parse(seen.files.all!).table]).toEqual(['podcast', 'podcast'])
  await ui.select({ key: 'with-you', value: 'off' })
  expect((await props('with-you')).value).toBe('off')
  expect(JSON.parse(seen.files.all!).withYou).toBeUndefined() // for this session only
  expect((await props('banter')).value).toBe('off')
  await ui.select({ key: 'banter', value: 'often' })
  expect([(await props('banter')).value, JSON.parse(seen.files.all!).banter]).toEqual(['often', 'often'])
  await ui.select({ key: 'you', value: 'none' })
  expect(JSON.parse(seen.files.all!).you).toBe('none')
  expect((await props('you')).value).toBe('none')
  expect(await ui.find({ key: 'your-style' })).toBeUndefined()
  await ui.unmount()
})

test('the panel changes everything the row does not show', async ($, on) => {
  const seen = world(on, { avatar: 'robot' })
  await run($)
  const ui = await $.ui.mount({ ...PANEL, surface: 'desktop' } as never)
  const value = async (key: string) => (await ui.find({ key }))?.props.value
  const labels = async (key: string) => ((await ui.find({ key }))?.props.options as { label: string }[]).map(({ label }) => label)
  await ui.select({ key: 'aloud', value: 'every' })
  await ui.select({ key: 'presence', value: 'always' })
  expect([await value('aloud'), await value('presence')]).toEqual(['every', 'always'])
  expect((await labels('voice')).slice(0, 2)).toEqual(['Beep-speak', 'Human: Puck US'])
  await ui.select({ key: 'voice', value: 'am_puck' })
  expect(JSON.parse(seen.files.s1!)).toEqual({ voices: { robot: 'am_puck' } })
  expect(seen.sent.at(-1)).toMatchObject({ cmd: 'say', text: 'Testing.', avatar: 'robot' })
  await ui.select({ key: 'speed', value: '1.2' })
  expect(seen.sent.at(-1)).toMatchObject({ cmd: 'say', speed: 1.2 })
  expect(await value('hide')).toBe('15')
  await ui.select({ key: 'hide', value: '5' })
  expect([await value('hide'), JSON.parse(seen.files.s1!).hideAfter]).toEqual(['5', 5])
  await ui.select({ key: 'show', value: 'bubbles' })
  expect(JSON.parse(seen.files.s1!)).toEqual({ voices: { robot: 'am_puck' }, speed: 1.2, hideAfter: 5, show: 'bubbles' })
  expect(JSON.parse(seen.files.all!)).toEqual({ avatar: 'robot' })
  await ui.select({ key: 'avatar', value: 'none' })
  expect(await ui.find({ key: 'show' })).toBeUndefined()
  expect(await value('voice')).toBe('voice:af_heart')
  await ui.select({ key: 'mode', value: 'off' })
  for (const key of ['aloud', 'presence', 'try']) expect(await ui.find({ key })).toBeUndefined()
  await ui.unmount()
})

test('an avatar puts a few words of his own before what is spoken as written', async ($, on) => {
  const seen = world(on, { avatar: 'owl', tools: 1, aloud: 'every', answer: 'Looking into it.' })
  await twoNotes($, seen)
  const lines = seen.sent.filter(m => m.cmd === 'say')
  expect(lines.map(m => m.text)).toEqual(['Hoo. Looking into it.', 'Hm. Looking into it.'])
  expect(lines.map(m => m.mood)).toEqual(['curious', undefined])
})

test('Haiku gets examples of how he talks, last of all', async ($, on) => {
  const seen = world(on, { avatar: 'owl' })
  await run($)
  expect(seen.systems[0]).toMatch(/You are Owl\. MANNER OF owl[\s\S]*Claude wrote: It rains\.\nOwl says: One gathers it rains\.$/)
})

test('without Haiku the answer is announced in his way', async ($, on) => {
  const seen = world(on, { avatar: 'owl', hasHaiku: false })
  await run($)
  expect(said(seen).at(-1)).toBe('My findings. It works now.')
})

test('the head stays at work while something runs in the background', async ($, on) => {
  const seen = world(on, { avatar: 'robot' })
  on('classic.Stop', () => ({}) as never)
  await run($)
  expect(seen.doing.at(-1)).toBe('idle')
  const stop = { hook_event_name: 'Stop', stop_hook_active: false, session_id: 's1', transcript_path: '', cwd: '/' }
  await $.classic.Stop({ ...stop, background_tasks: [] } as never)
  expect(seen.doing.at(-1)).toBe('idle')
  await $.classic.Stop({ ...stop, background_tasks: [{ id: 'b', type: 'shell', status: 'running', description: 'build' }] } as never)
  expect(seen.doing.at(-1)).toBe('background')
  for await (const _ of $.turn.step(STEP as never)) void _ // the turn that the finished task starts
  await settle($)
  expect(seen.doing.slice(-2)).toEqual(['working', 'idle'])
})

test('a session has its own settings over the global ones, and can go back to them', async ($, on) => {
  const seen = world(on, { avatar: 'robot', presence: 'always' })
  await run($)
  const ui = await $.ui.mount({ ...PANEL, surface: 'desktop' } as never)
  const value = async (key: string) => (await ui.find({ key }))?.props.value
  expect(await ui.find({ key: 'forget' })).toBeUndefined()
  // Its own.
  await ui.select({ key: 'presence', value: 'front' })
  await ui.select({ key: 'avatar', value: 'owl' })
  await ui.select({ key: 'voice', value: 'am_adam' })
  // The global ones are as they were, and change without touching what the session chose.
  await ui.press({ key: 'scope-all' })
  expect([await value('presence'), await value('avatar'), await value('aloud')]).toEqual(['always', 'robot', 'off'])
  await ui.select({ key: 'presence', value: 'background' })
  await ui.select({ key: 'aloud', value: 'every' })
  await ui.select({ key: 'voice', value: 'am_puck' })
  expect(JSON.parse(seen.files.all!).voices).toEqual({ robot: 'am_puck' })
  await ui.press({ key: 'scope-session' })
  expect([await value('presence'), await value('avatar'), await value('voice')]).toEqual(['front', 'owl', 'am_adam'])
  expect(await value('aloud')).toBe('every') // not chosen here, so it follows
  // Back to global.
  await ui.press({ key: 'forget' })
  expect([await value('presence'), await value('avatar'), await value('voice')]).toEqual(['background', 'robot', 'am_puck'])
  expect(seen.files.s1).toBe('{}')
  expect(await ui.find({ key: 'forget' })).toBeUndefined()
  // A global avatar comes along at once in a session without its own.
  await ui.press({ key: 'scope-all' })
  await ui.select({ key: 'avatar', value: 'owl' })
  expect(JSON.parse(seen.files.all!).avatar).toBe('owl')
  expect(seen.sent.at(-1)).toMatchObject({ text: 'Hello from owl.', avatar: 'owl' })
  await ui.unmount()
})

test('the panel chooses the models, says what they cost, and Haiku helps out when one fails', async ($, on) => {
  const seen = world(on, { aloud: 'haiku' })
  await run($)
  expect([seen.models, seen.room]).toEqual([['claude-haiku-5-5'], 300])
  const ui = await $.ui.mount({ ...PANEL, surface: 'desktop' } as never)
  expect((await ui.find({ key: 'answer-model' }))?.props.value).toBe('claude-haiku-5-5')
  expect((await ui.find({ key: 'thought-model' }))?.props.value).toBe('claude-haiku-5-5')
  await ui.select({ key: 'answer-model', value: 'claude-opus-5-6' })
  seen.models.length = 0
  await run($)
  expect(seen.models).toEqual(['claude-opus-5-6'])
  expect(seen.room).toBeGreaterThan(1500) // it always thinks, out of the same allowance
  await ui.select({ key: 'answer-model', value: 'claude-fable-5-2' })
  seen.models.length = 0
  seen.sent.length = 0
  await run($)
  expect(seen.models).toEqual(['claude-fable-5-2', 'claude-haiku-5-5'])
  expect(said(seen)).toEqual(['All fixed.', 'Want me to ship it?'])
  await ui.select({ key: 'aloud', value: 'off' })
  expect(await ui.find({ key: 'thought-model' })).toBeUndefined()
  await ui.select({ key: 'mode', value: 'voice' })
  expect(await ui.find({ key: 'answer-model' })).toBeUndefined()
  await ui.unmount()
})

test('an avatar added later is in the menu after the next message', async ($, on) => {
  const seen = world(on, { avatar: 'robot' })
  await run($)
  const ui = await $.ui.mount({ plugin: 'prattlings', surface: 'desktop', component: 'AbovePrompt', props: {} } as never)
  const names = async () => ((await ui.find({ key: 'avatar' }))?.props.options as { label: string }[]).map(({ label }) => label)
  expect(await names()).not.toContain('Newcomer')
  seen.added.push('new')
  await run($)
  expect(await names()).toContain('Newcomer')
  await ui.unmount()
})

test('notes come as thoughts, the first line and answers as speech', async ($, on) => {
  const seen = world(on, { avatar: 'robot', tools: 1, aloud: 'every', answer: 'Looking into it.' })
  await twoNotes($, seen)
  expect(seen.sent.filter(m => m.cmd === 'say').map(m => m.kind)).toEqual([undefined, 'thought'])
})

test('the stop button is there from the first sentence until the last is done', async ($, on) => {
  const seen = world(on)
  const hear = async (event: object) => (seen.tell(event), settle($))
  await run($)
  expect(said(seen).length).toBe(2)
  const ui = await $.ui.mount({ plugin: 'prattlings', surface: 'desktop', component: 'AbovePrompt', props: {} } as never)
  const isThere = async () => (await ui.find({ key: 'stop' })) !== undefined
  expect(await isThere()).toBe(false)
  await hear({ ev: 'speaking', id: 1 })
  await hear({ ev: 'done', id: 1 })
  expect(await isThere()).toBe(true)
  await hear({ ev: 'speaking', id: 2 })
  await hear({ ev: 'done', id: 2 })
  expect(await isThere()).toBe(false)
  await ui.unmount()
})

test('a session that ends says so, and a reload does not', async ($, on) => {
  const seen = world(on, { avatar: 'robot' })
  await run($)
  await $.session.end({ reason: 'unload', sessionId: 's1' } as never)
  expect(seen.opened).toBeDefined()
  await $.session.end({ reason: 'other', sessionId: 's1' } as never)
  await settle($)
  expect(seen.opened).toBeUndefined()
})

test('what the plugin kept itself before is handed to the host once, and not over a newer choice', async ($, on) => {
  const seen = world(on, { avatar: 'robot', ownAvatars: { s1: 'owl', s2: 'robot' } })
  seen.files.all = '{"avatar":"none"}'
  await run($)
  expect(JSON.parse(seen.files.all)).toEqual({ avatar: 'none' })
  expect(JSON.parse(seen.files.s1!)).toEqual({ avatar: 'owl' })
  seen.files.s1 = '{"avatar":"robot"}' // chosen later, in another way
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  await settle($)
  expect(JSON.parse(seen.files.s1!)).toEqual({ avatar: 'robot' })
})

test('a change made elsewhere shows at once', async ($, on) => {
  const seen = world(on, { avatar: 'robot' })
  await run($)
  const ui = await $.ui.mount({ ...PANEL, surface: 'desktop' } as never)
  seen.files.s1 = '{"show":"bubbles"}'
  seen.tell({ ev: 'settings', id: null })
  await settle($)
  expect((await ui.find({ key: 'show' }))?.props.value).toBe('bubbles')
  await ui.unmount()
})

test('a setting the host does not take leaves everything as it was', async ($, on) => {
  const seen = world(on, { canOpen: false })
  await run($)
  const ui = await $.ui.mount({ plugin: 'prattlings', surface: 'desktop', component: 'AbovePrompt', props: {} } as never)
  await ui.select({ key: 'avatar', value: 'owl' })
  expect((await ui.find({ key: 'avatar' }))?.props.value).toBe('voice:af_heart')
  expect(seen.files).toEqual({})
  await ui.unmount()
})

test('what is said to the avatar is added to the message box', async ($, on) => {
  const seen = world(on, { avatar: 'robot' })
  await run($)
  expect(seen.opened?.listens).toBe(true)
  seen.box = 'First this.'
  seen.tell({ ev: 'heard', text: 'And make it blue.', isSure: null })
  await settle($)
  expect(seen.box).toBe('First this. And make it blue.')
  expect(seen.submitted).toEqual(['please fix it'])
})

test('without a message box the words are kept, and said so quietly, until there is one', async ($, on) => {
  const seen = world(on, { avatar: 'robot' })
  await run($)
  seen.box = undefined
  for (const text of ['Make it blue.', 'And smaller.']) {
    seen.tell({ ev: 'heard', text })
    await settle($)
  }
  expect(seen.sent.at(-1)).toMatchObject({ cmd: 'say', quietly: true })
  await seen.clock.advance(2500)
  await settle($)
  seen.box = ''
  await seen.clock.advance(2500)
  await settle($)
  expect(seen.box).toBe('Make it blue. And smaller.')
  await seen.clock.advance(9000)
  await settle($)
  expect(seen.box).toBe('Make it blue. And smaller.')
})

test('with Send the words go to Claude, unless the person stopped them', async ($, on) => {
  const seen = world(on, { avatar: 'robot' })
  await run($)
  seen.tell({ ev: 'listener', with: 'moonshine', status: 'ready' })
  await settle($)
  const ui = await $.ui.mount({ ...PANEL, surface: 'desktop' } as never)
  await ui.select({ key: 'when-heard', value: 'send' })
  expect(seen.opened?.confirm).toBe(0.5)
  seen.tell({ ev: 'heard', text: 'Run the tests.', isSure: true })
  await settle($)
  expect([seen.submitted.at(-1), seen.asUser]).toEqual(['Run the tests.', true])
  expect(seen.doing.at(-1)).toBe('working')
  seen.tell({ ev: 'heard', text: 'Delete it all.', isSure: false })
  await settle($)
  expect([seen.submitted.at(-1), seen.box]).toEqual(['Run the tests.', 'Delete it all.'])
  await ui.unmount()
})

test('the panel chooses the model that listens, for all, and tells how far it is', async ($, on) => {
  const seen = world(on)
  await run($)
  const ui = await $.ui.mount({ ...PANEL, surface: 'desktop' } as never)
  expect((await ui.find({ key: 'listens' }))?.props.value).toBe('none')
  expect(await ui.find({ key: 'when-heard' })).toBeUndefined()
  await ui.select({ key: 'listens', value: 'moonshine' })
  expect(JSON.parse(seen.files.all!)).toEqual({ listensWith: 'moonshine' })
  seen.tell({ ev: 'listener', with: 'moonshine', status: 'fetching', done: 0.42 })
  await settle($)
  expect((await ui.find({ key: 'listens' }))?.props.value).toBe('moonshine')
  expect(await ui.find({ key: 'when-heard' })).toBeDefined()
  expect((await ui.find({ key: 'called' }))?.props.value).toBe('off')
  await ui.select({ key: 'called', value: 'on' })
  expect(JSON.parse(seen.files.all!)).toEqual({ listensWith: 'moonshine', comesWhenCalled: true })
  seen.tell({ ev: 'listener', with: 'moonshine', status: 'ready', names: 'ready' })
  await settle($)
  expect((await ui.find({ key: 'called' }))?.props.value).toBe('on')
  await ui.unmount()
})
