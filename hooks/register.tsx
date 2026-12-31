import { atom, read, update } from 'claude-code'
import type { Child, EngineInterface, Register } from 'claude-code'

import type { Aloud, Avatar, Banter, Comes, Controls, Layers, Line, LineFor, Listener, Presence, Scope, Show, Table, WhenHeard } from '../types'
import { BLEEP, parseAvatar } from './avatars'
import { ACTING, ask, askAloud, AWAY, feeling, inManner, limits, MODEL, MODELS, SILENT, SYSTEM, THINKING_SYSTEM } from './haiku'
import { isSelected } from './layout'
import { withSummaries } from './settings'
import { clean, splitFirst, withoutSummary } from './text'

const DEFAULTS: Controls = {
  isMuted: false,
  hasHaiku: true,
  hasReasons: true,
  aloud: 'off',
  presence: 'critical',
  avatar: 'none',
}
const SAVED = 'controls'
/** What each session chose for itself, by the session's id; and in version 0.2, only its avatar. */
const OWN = 'sessions'
const OWN_AVATARS = 'avatars'

/** Thoughts drawn from the thinking itself: the least time between two, and before a turn's first. */
const THOUGHT_EVERY = 20_000
const THOUGHT_FIRST = 6_000
/** Fewer new characters than this are not worth a Haiku call. */
const THOUGHT_CHARS = 200

const WORDS = { replies: 'Replies', aloud: 'Thoughts', presence: 'When', avatar: 'Claude', settings: 'Settings', read: 'Read all', stop: 'Stop' }
const EMOJIS = { replies: '💬', aloud: '💭', presence: '🪟', avatar: '🤖', settings: '⚙️', read: '📖', stop: '⏹️' }
/** The labels of the menus and the button: WORDS, or EMOJIS. */
const LABELS: typeof WORDS = WORDS

const MODES = [
  { value: 'off', label: 'Off' },
  { value: 'voice', label: 'Basic' },
  { value: 'haiku', label: 'Smart' },
]

const ALOUD: { value: Aloud; label: string }[] = [
  { value: 'off', label: 'Off' },
  { value: 'every', label: 'All' },
  { value: 'haiku', label: 'Smart' },
]

const PRESENCE: { value: Presence; label: string }[] = [
  { value: 'always', label: 'Always' },
  { value: 'critical', label: 'Critical' },
  { value: 'background', label: 'Away' },
  { value: 'front', label: 'Front' },
]

const SHOWS: { value: Show; label: string }[] = [
  { value: 'both', label: 'Voice and bubbles' },
  { value: 'voice', label: 'Voice only' },
  { value: 'bubbles', label: 'Bubbles only' },
  { value: 'silent thoughts', label: 'Silent thoughts' },
]
const COMES: { value: Comes; label: string }[] = [
  { value: 'speaking', label: 'When you speak' },
  { value: 'spoken to', label: 'When somebody speaks' },
  { value: 'always', label: 'Always' },
]
const WITH_YOU = [
  { value: 'on', label: 'Comes up' },
  { value: 'off', label: 'Stays away' },
]
const BANTER: { value: Banter; label: string }[] = [
  { value: 'off', label: 'Off' },
  { value: 'sometimes', label: 'Now and then' },
  { value: 'often', label: 'Often' },
  { value: 'silent', label: 'Now and then, in bubbles only' },
]
const TABLES: { value: Table; label: string }[] = [
  { value: 'apart', label: 'Across the screen' },
  { value: 'conference', label: 'At a conference table' },
  { value: 'dinner', label: 'At a dinner table' },
  { value: 'podcast', label: 'At a podcast desk' },
  { value: 'beside', label: 'Next to each other' },
]
const HIDES = [
  { value: '5', label: 'After 5 minutes' },
  { value: '15', label: 'After 15 minutes' },
  { value: '30', label: 'After 30 minutes' },
  { value: '60', label: 'After an hour' },
  { value: '0', label: 'Never' },
]
const HIDE_AFTER = 15
/** In the menus Replies and Claude: neither voice nor avatar. */
const OFF = 'off'

const LISTENS = [
  { value: 'none', label: 'Off' },
  { value: 'moonshine', label: 'Moonshine: English' },
  { value: 'parakeet', label: 'Parakeet: 25 languages' },
]
const LISTENS_ABOUT: Record<string, string> = {
  none: 'Choose a model, and you can click an avatar and talk to Claude. Nothing you say leaves your computer.',
  moonshine: 'Moonshine shows your words while you speak. A download of about 160 MB, and 350 MB of memory while in use.',
  parakeet: 'Parakeet is for other languages: good in English, weaker in Swedish. A download of about 660 MB, and 1.5 GB of memory while in use.',
}
const CALLED = [
  { value: 'off', label: 'Off' },
  { value: 'on', label: 'On' },
]
const CALLED_ABOUT = {
  off: 'For all sessions. On: say "Hey NAME" and what you want, without a click. The microphone is then always open. The sound is only searched for the names, on this computer, and forgotten.',
  fetching: 'For all sessions. A small model for the names is being fetched, about 40 MB.',
  ready: 'For all sessions. Say "Hey NAME, run the tests again", or only his name and wait for the bubble. The microphone is open all the time.',
  failed: 'The model for the names could not be fetched. Switch it off and on to try again.',
} as const
const WHEN_HEARD: { value: WhenHeard; label: string }[] = [
  { value: 'fill', label: 'Fill in' },
  { value: 'send', label: 'Send' },
]
/** Seconds to stop what was heard from being sent. */
const THINK_AGAIN = 0.5
const SPEEDS = [0.8, 0.9, 1, 1.1, 1.2, 1.35, 1.5]

/** The settings panel. */
const PANE = 'prattlings-settings'

/** An 'avatar' of this kind is a plain voice without a head. */
const PLAIN = 'voice:'
const PLAIN_VOICES = [
  ['af_heart', 'Heart US'],
  ['af_bella', 'Bella US'],
  ['af_alloy', 'Alloy US'],
  ['af_aoede', 'Aoede US'],
  ['af_jessica', 'Jessica US'],
  ['af_kore', 'Kore US'],
  ['af_nicole', 'Nicole US'],
  ['af_nova', 'Nova US'],
  ['af_river', 'River US'],
  ['af_sarah', 'Sarah US'],
  ['af_sky', 'Sky US'],
  ['am_adam', 'Adam US'],
  ['am_echo', 'Echo US'],
  ['am_eric', 'Eric US'],
  ['am_fenrir', 'Fenrir US'],
  ['am_liam', 'Liam US'],
  ['am_michael', 'Michael US'],
  ['am_onyx', 'Onyx US'],
  ['am_puck', 'Puck US'],
  ['am_santa', 'Santa US'],
  ['bf_alice', 'Alice UK'],
  ['bf_emma', 'Emma UK'],
  ['bf_isabella', 'Isabella UK'],
  ['bf_lily', 'Lily UK'],
  ['bm_daniel', 'Daniel UK'],
  ['bm_fable', 'Fable UK'],
  ['bm_george', 'George UK'],
  ['bm_lewis', 'Lewis UK'],
  ['bleep', 'Bleep'],
].map(([voice, name]) => ({ value: `${PLAIN}${voice}`, label: `Voice: ${name}` }))

const controls = atom({ plugin: 'prattlings', key: 'controls' } as const, DEFAULTS)
const isSpeaking = atom({ plugin: 'prattlings', key: 'isSpeaking' } as const, false)
/** Claude Code's own showThinkingSummaries: without it, thinking arrives with no text. */
const hasSummaries = atom({ plugin: 'prattlings', key: 'hasSummaries' } as const, false)
const avatars = atom({ plugin: 'prattlings', key: 'avatars' } as const, [] as Avatar[])
const layers = atom({ plugin: 'prattlings', key: 'layers' } as const, { all: { ...DEFAULTS, show: 'both', voices: {} }, own: {} } as Layers)
const listener = atom({ plugin: 'prattlings', key: 'listener' } as const, { with: 'none', status: 'none' } as Listener)
/** Which of the two the settings panel changes. */
const scope = atom({ plugin: 'prattlings', key: 'scope' } as const, 'session' as Scope)
const lastReply = atom({ plugin: 'prattlings', key: 'lastReply' } as const, '')

let speed = 1
/** The voice without an avatar. */
let plainVoice = 'af_heart'
/** Reasons, Thinking text and thoughts drawn from Claude's thinking itself: hidden and off unless the plugin's setting is on. */
let hasThinkingFeatures = false
let folderOption = '~/.claude-speech'

/** The relay to the host, which speaks for all sessions; see claude/connect.py. */
let child: Child | null = null
/** What this session was opened with there. */
let opened = ''
/** Sentences on their way, by number, until the host says that they are done. */
let underWay = new Set<number>()
let sayings = 0
/** Settings on their way to the host, by number, until it says whether it has taken them. */
let changes = new Map<number, (isDone: boolean) => void>()
let changeCount = 0
/** What was said to the avatar while there was no message box to put it in. */
let kept: string[] = []
let sends: Promise<unknown> = Promise.resolve()
/** Raised whenever speech is cut off, so that late work knows it is no longer wanted. */
let round = 0
let lastMessage = ''
let isAsking = false
let hasWarned = false
/** A person wrote, and has not heard back yet: Claude's first words go straight to the voice. */
let owesReply = false
let summary = new AbortController()

/** This turn's thinking, for the answer; and the part no thought has been drawn from yet. */
let thinking = ''
let fresh = ''
let said: string[] = []
let nextThoughtAt = 0
let isPondering = false
/** A line Claude wrote between steps waits for Haiku's verdict; unlike thinking, it is never skipped. */
let hasNote = false
let thought = new AbortController()

/** Timings and faults, never message text: to the debug log, and to speech.log while the voice runs. */
const note = ($: EngineInterface, text: string) => {
  $.ui.log(`prattlings: ${text}`, { to: 'debug' })
  if (child) $.process.send({ token: child, text: `${JSON.stringify({ cmd: 'log', text })}\n` }).catch(() => {})
}

const listen = async ($: EngineInterface, token: Child) => {
  let held = ''
  try {
    for (;;) {
      const piece = await $.process.read({ token })
      if ('exit' in piece) break
      if (!('text' in piece)) continue
      if (piece.stream === 'stderr') {
        note($, piece.text.slice(0, 500))
        continue
      }
      const lines = (held + piece.text).split('\n')
      held = lines.pop() ?? ''
      for (const line of lines.filter(Boolean)) {
        const event = JSON.parse(line) as { ev: string; id?: number; message?: string; text?: string; isSure?: boolean | null }
        const { ev, id, message } = event
        if (ev === 'heard' && event.text) aside($, takeIn($, event.text, event.isSure === true))
        if (ev === 'listener') await update($, listener, () => event as unknown as Listener)
        if (ev === 'done' && id !== undefined) underWay.delete(id)
        if (ev === 'speaking') await update($, isSpeaking, () => true)
        if (ev === 'done' && underWay.size === 0) await update($, isSpeaking, () => false)
        if (ev === 'error') note($, `host: ${message}`)
        // Changed here, in another session or in the avatar's own menu.
        if (ev === 'settings' || ev === 'opened') await refresh($)
        if ((ev === 'settings' || ev === 'error') && id != null) changes.get(id)?.(ev === 'settings')
      }
    }
  } catch (error) {
    note($, `speech program ended: ${error}`)
  }
  if (child === token) {
    child = null
    underWay = new Set()
    for (const settle of changes.values()) settle(false)
  }
  await update($, isSpeaking, () => false)
}

const speechFolder = async ($: EngineInterface) => {
  const home = (await $.env.get('USERPROFILE')) ?? (await $.env.get('HOME')) ?? ''
  return folderOption.replace(/^~(?=[\\/]|$)/, home).replaceAll('\\', '/')
}

/** Whether another session is open in the app instead of this one; false when it cannot be told. */
const isOtherSessionOpen = async ($: EngineInterface): Promise<boolean> => {
  try {
    const { content } = await $.mcp.call('ccd_window', 'get_window_layout')
    const report = content.map(block => ('text' in block ? String(block.text) : '')).join('')
    const selected = isSelected(report)
    note($, `session: ${selected === undefined ? 'unknown' : selected ? 'selected' : 'not selected'}`)
    return selected === false
  } catch (error) {
    note($, `session unknown, taken as selected: ${error}`)
    return false
  }
}

/** Whether the Claude window is covered or minimized; false when it cannot be told. */
const isWindowHidden = async ($: EngineInterface): Promise<boolean> => {
  try {
    const { CLAUDE_PLUGIN_ROOT: root } = await $.process.hookEnv()
    const python = `${await speechFolder($)}/venv/Scripts/python.exe`
    const { stdout } = await $.process.run([python, `${root}/claude/window.py`], { timeoutMs: 3000 })
    note($, `window: ${stdout.trim()}`)
    return /background|minimized/.test(stdout)
  } catch (error) {
    note($, `window unknown, taken as in front: ${error}`)
    return false
  }
}

/** Whether to speak now, given what the person has in view; 'critical' leaves it to Haiku. */
const occasion = async ($: EngineInterface): Promise<'speak' | 'critical' | 'silent'> => {
  const { isMuted, hasHaiku, presence } = { ...DEFAULTS, ...(await read($, controls)) }
  if (isMuted) return 'silent'
  if (presence === 'always' || (presence === 'critical' && !hasHaiku)) return 'speak'
  const isAway = (await isOtherSessionOpen($)) || (await isWindowHidden($))
  if (presence === 'critical') return isAway ? 'critical' : 'speak'
  return isAway === (presence === 'background') ? 'speak' : 'silent'
}

const start = async ($: EngineInterface): Promise<Child> => {
  if (child) return child
  const folder = await speechFolder($)
  const { CLAUDE_PLUGIN_ROOT: root } = await $.process.hookEnv()
  const { token } = await $.process.open({
    argv: [`${folder}/venv/Scripts/python.exe`, '-u', `${root}/claude/connect.py`, folder],
  })
  child = token
  opened = ''
  aside($, listen($, token))
  return token
}

/** Who this session is to the host. Which avatar, voice and speed it has, the host knows; the plugin's options are for who chose none. */
const introduction = async ($: EngineInterface, session: string) => {
  const now = { ...DEFAULTS, ...(await read($, controls)) }
  return JSON.stringify({
    cmd: 'open',
    session,
    label: (await $.session.cwd()).split(/[\\/]/).at(-1),
    ...(now.avatar === 'none' && { voice: plainVoice }),
    ...(now.speed === undefined && speed !== 1 && { speed }),
    quiet: now.isMuted,
    listens: true,
    ...(now.whenHeard === 'send' && { confirm: THINK_AGAIN }),
  })
}

/**
 * Sends one message to the host, in order, and before it what this session is when that changed.
 * Never throws: speech must not hurt a reply. Returns whether it was sent.
 */
const send = ($: EngineInterface, message: { cmd: string } & Record<string, unknown>, of?: string): Promise<boolean> => {
  const sending = sends.then(async () => {
    const isLast = message.cmd === 'stop' || message.cmd === 'close'
    if (isLast && !child) return false
    for (const isRetry of [false, true]) {
      try {
        const session = of ?? (await $.session.id())
        const token = await start($)
        const open = isLast ? opened : await introduction($, session)
        const lines = [...(open === opened ? [] : [open]), JSON.stringify({ ...message, session })]
        await $.process.send({ token, text: lines.map(line => `${line}\n`).join('') })
        opened = message.cmd === 'close' ? '' : open
        return true
      } catch (error) {
        child = null
        if (!isRetry) continue
        note($, `cannot speak: ${error}`)
        if (!hasWarned) $.ui.toast('Prattlings: the speech program could not start.')
        hasWarned = true
      }
    }
    return false
  })
  sends = sending
  return sending
}

/** Has the host change what the person chose, and waits until that counts here. Returns whether it did. */
const askHost = async ($: EngineInterface, message: { cmd: 'choose' | 'reset' } & Record<string, unknown>): Promise<boolean> => {
  const id = (changeCount += 1)
  const answer = new Promise<boolean>(resolve => changes.set(id, resolve))
  try {
    return (await send($, { ...message, id })) && (await answer)
  } finally {
    changes.delete(id)
  }
}

/** Work nobody waits for. It may still be going when the plugin is unloaded, and then fails: that goes to the log. */
const aside = ($: EngineInterface, work: Promise<unknown>) => {
  work.catch(error => note($, `aside: ${error}`))
}

/** The avatar this session uses, or none. */
const wornAvatar = async ($: EngineInterface): Promise<Avatar | undefined> => {
  const { avatar } = { ...DEFAULTS, ...(await read($, controls)) }
  return (await read($, avatars)).find(({ id, isPerson }) => id === avatar && !isPerson)
}

/** Finds the avatars that come with the plugin, and the person's own in the speech folder. */
const findAvatars = async ($: EngineInterface) => {
  const { CLAUDE_PLUGIN_ROOT: root } = await $.process.hookEnv()
  const found = new Map<string, Avatar>()
  for (const place of [`${String(root).replaceAll('\\', '/')}/avatars`, `${await speechFolder($)}/avatars`]) {
    try {
      for (const { name: id, kind } of await $.fs.list(place)) {
        if (kind !== 'dir') continue
        const folder = `${place}/${id}`
        const avatar = parseAvatar(id, folder, String(await $.fs.read(`${folder}/avatar.json`).catch(() => '')))
        if (avatar) found.set(id, avatar)
      }
    } catch {
      // The person may have no avatars of their own.
    }
  }
  const now = [...found.values()]
  if (JSON.stringify(now) !== JSON.stringify(await read($, avatars))) await update($, avatars, () => now)
}

/** 'background': Claude has answered, but something it started still runs. */
type Doing = 'idle' | 'hello' | 'working' | 'background' | 'curious' | 'worried'

/** What the head was told last, and when: during long work he hears it again now and then. */
let told: { doing: Doing; at: number } = { doing: 'idle', at: 0 }
const TELL_EVERY = 60_000

/** What the host calls it. */
const STATES: Record<Doing, string> = {
  idle: 'idle',
  hello: 'hello',
  working: 'working',
  background: 'background',
  curious: 'waiting',
  worried: 'failed',
}

/** Tells the host what Claude is doing, for this session's head; and so that the voice is ready in time. */
const act = async ($: EngineInterface, doing: Doing, isNeeded = false) => {
  told = { doing, at: await $.clock.now() }
  // A session that is off has no avatar either and needs no host, unless it has one to tell that this changed.
  if (!child && !isNeeded && (await read($, controls)).isMuted) return
  await send($, { cmd: 'state', doing: STATES[doing] })
}

const say = async ($: EngineInterface, text: string, spokenRound = round, mood?: string, kind?: 'thought') => {
  const { isMuted } = await read($, controls)
  if (isMuted || !text.trim() || spokenRound !== round) return
  const avatar = await wornAvatar($)
  sayings += 1
  underWay.add(sayings)
  await send($, { cmd: 'say', id: sayings, text, ...(avatar && { mood, kind }) })
}

/** Claude is stopped until the person answers: critical by itself, with no need to ask Haiku. */
const sayWaiting = async ($: EngineInterface, text: string) => {
  const mine = round
  if ((await occasion($)) !== 'silent') await say($, text, mine, 'curious')
}

let usedLines: string[] = []

/** One of the avatar's own lines for an occasion, and not one that was said lately. */
const lineFor = async ($: EngineInterface, when: LineFor): Promise<Line | undefined> => {
  const lines = (await wornAvatar($))?.lines?.[when] ?? []
  const unused = lines.filter(({ say }) => !usedLines.includes(say))
  const choices = unused.length ? unused : lines
  const line = choices[Math.floor(await $.clock.now()) % choices.length]
  if (line) usedLines = [...usedLines, line.say].slice(-5)
  return line
}

/** Says Claude's words as written, after a few of the avatar's own. */
const sayWritten = async ($: EngineInterface, text: string, mine: number, when: LineFor, kind?: 'thought') => {
  const line = text.trim() && !(await read($, controls)).isMuted ? await lineFor($, when) : undefined
  await say($, line ? `${line.say} ${text}` : text, mine, line?.mood, kind)
}

/** Adds the words to what is in the message box. Returns whether they are there. */
const fillIn = async ($: EngineInterface, words: string): Promise<boolean> => {
  const { text: before } = await $.prompt.read()
  const text = before && !/\s$/.test(before) ? ` ${words}` : words
  const { isFilled, refusal } = await $.prompt.fill({ text, mode: 'append' })
  // No answer: they may have landed all the same.
  return isFilled || (refusal === 'unanswered' && (await $.prompt.read()).text.endsWith(words))
}

const KEEP_TRYING = 2000

/** What the person said to the avatar: into the message box, when there is one, or to Claude at once. */
const takeIn = async ($: EngineInterface, words: string, isToSend: boolean) => {
  if (isToSend) {
    await heed($, words)
    // As when it is typed: while Claude works, it is heard at the next step.
    // asUser: they are the person's own words, so Claude reads them without a note that a plugin sent them.
    await $.prompt.submit({ text: words, asUser: true, ...(told.doing === 'working' && { wait: false }) })
    return
  }
  const isWaiting = kept.length > 0
  if (!isWaiting && (await fillIn($, words))) return
  kept.push(words)
  if (isWaiting) return
  // The session is not on the screen, or a question is in the way.
  await send($, { cmd: 'say', text: 'I will keep that until you open this session.', mood: 'curious', quietly: true })
  while (kept.length > 0) {
    await $.clock.sleep(KEEP_TRYING)
    if (await fillIn($, kept.join(' '))) kept = []
  }
}

const sayPermission = async ($: EngineInterface) =>
  sayWaiting($, (await lineFor($, 'permission'))?.say ?? 'I need your permission to continue.')

const hush = ($: EngineInterface) => {
  round += 1
  summary.abort()
  thought.abort()
  return send($, { cmd: 'stop' })
}

/** The person wrote or said something: the voice stops, and Claude gets to work. */
const heed = async ($: EngineInterface, text: string) => {
  lastMessage = text
  owesReply = true
  aside($, hush($))
  // A reload does not start the plugin again when only avatars are new, so look for them here too.
  await findAvatars($).catch(error => note($, `avatars: ${error}`))
  await refresh($)
  aside($, act($, 'working')) // the host loads the voice now, so that it is ready for the answer
}

/** One Haiku call decides whether the reply is for the person, and words it. */
const speakReply = async ($: EngineInterface, reply: string, forced?: string): Promise<void> => {
  if (!forced) await refresh($) // another session may have changed the settings of all
  // Values kept from before a setting existed fall back to its default.
  const { isMuted, hasHaiku, hasReasons, answerModel } = { ...DEFAULTS, ...(await read($, controls)) }
  const model = forced ?? answerModel ?? MODEL
  if (isMuted || !reply.trim()) return
  const mine = round
  thought.abort() // the answer is here: a thought about it would come too late
  const when = await occasion($)
  if (when === 'silent') return
  if (!hasHaiku) return sayWritten($, withoutSummary(reply), mine, 'answer')
  summary = new AbortController()
  const startedAt = await $.clock.now()
  let held = ''
  let spoken = 0
  const avatar = await wornAvatar($)
  const acting = avatar ? ACTING + inManner(avatar) : ''
  const speak = (sentence: string) => {
    const { mood, words } = feeling(sentence)
    return say($, clean(words), mine, mood)
  }
  try {
    const stream = $.model.stream(
      {
        ...limits(model, 300, 12_000),
        system: (when === 'critical' ? SYSTEM + AWAY : SYSTEM) + acting,
        prompt: ask(lastMessage, reply, hasThinkingFeatures && hasReasons ? thinking : ''),
      },
      { signal: summary.signal },
    )
    for await (const { text } of stream) {
      held += text
      if (SILENT.startsWith(held.trim().slice(0, SILENT.length))) continue
      for (let cut = splitFirst(held); cut.isWhole; cut = splitFirst(held)) {
        if (!spoken) note($, `first words after ${(await $.clock.now()) - startedAt} ms`)
        held = cut.rest
        spoken += 1
        await speak(cut.first)
      }
    }
    const result = await stream.result
    if (result.isAnswered) {
      const isSilent = !spoken && held.trim().startsWith(SILENT)
      note($, `${isSilent ? 'silent' : 'spoke'}; summary took ${(await $.clock.now()) - startedAt} ms; ${thinking.length} characters of thinking`)
      if (!isSilent) await speak(held)
      return
    }
    note($, `no summary: ${result.reason}`)
  } catch (error) {
    note($, `no summary: ${error}`)
  }
  if (spoken || mine !== round) return
  // A model the plan does not have, say: Haiku still can.
  if (model !== MODEL) return speakReply($, reply, MODEL)
  await sayWritten($, withoutSummary(reply), mine, 'answer')
}

/** Offers Haiku a note at once, or thinking now and then; it says one sentence, or keeps it internal. */
const ponder = async ($: EngineInterface) => {
  if (isPondering || !fresh.trim()) return
  if (!hasNote && (!hasThinkingFeatures || fresh.length < THOUGHT_CHARS)) return
  isPondering = true
  try {
    const { isMuted, hasHaiku, aloud, thoughtModel = MODEL } = { ...DEFAULTS, ...(await read($, controls)) }
    const now = await $.clock.now()
    const isWanted = !isMuted && hasHaiku && aloud === 'haiku'
    if (!isWanted || (!hasNote && (now < nextThoughtAt || (await read($, isSpeaking))))) {
      hasNote = false
      return
    }
    hasNote = false
    nextThoughtAt = now + THOUGHT_EVERY
    const mine = round
    const when = await occasion($)
    if (when === 'silent') return
    const avatar = await wornAvatar($)
    const acting = avatar ? ACTING + inManner(avatar) : ''
    const material = fresh
    fresh = ''
    thought = new AbortController()
    const { signal } = thought
    const result = await $.model.complete(
      {
        ...limits(thoughtModel, 100, 8_000),
        system: (when === 'critical' ? THINKING_SYSTEM + AWAY : THINKING_SYSTEM) + acting,
        prompt: askAloud(lastMessage, said, material),
      },
      { signal },
    )
    if (!result.isAnswered || signal.aborted) return
    const text = result.text.trim()
    const isInternal = text.startsWith(SILENT)
    note($, `thought ${isInternal ? 'kept internal' : 'spoken'} after ${(await $.clock.now()) - now} ms`)
    if (isInternal) return
    const { mood, words } = feeling(text)
    said.push(words)
    await say($, clean(words), mine, mood, 'thought')
  } catch (error) {
    note($, `no thought: ${error}`)
  } finally {
    isPondering = false
    if (hasNote) aside($, ponder($))
  }
}

const toggleSummaries = async ($: EngineInterface) => {
  const isOn = !(await read($, hasSummaries))
  try {
    const home = (await $.env.get('USERPROFILE')) ?? (await $.env.get('HOME')) ?? ''
    const path = `${home}/.claude/settings.json`
    await $.fs.write(path, withSummaries(await $.fs.read(path), isOn))
    await update($, hasSummaries, () => isOn)
  } catch (error) {
    note($, `setting not changed: ${error}`)
    $.ui.toast('Prattlings: could not change the thinking text setting.')
  }
}

const readFile = async ($: EngineInterface, name: string): Promise<unknown> => {
  try {
    return JSON.parse(String(await $.fs.read(`${await speechFolder($)}/${name}.json`)))
  } catch {
    return undefined
  }
}

/** Whether a host still runs from before the plugin was updated. It makes way as soon as a newer plugin connects, so one has to. */
const isHostOld = async ($: EngineInterface): Promise<boolean> => {
  const { build } = record(await readFile($, 'host')) as { build?: number }
  if (typeof build !== 'number') return false
  try {
    const { CLAUDE_PLUGIN_ROOT: root } = await $.process.hookEnv()
    return build < Number(/^BUILD = (\d+)/m.exec(String(await $.fs.read(`${root}/host/host.py`)))?.[1])
  } catch {
    return false
  }
}

const isShow = (value: unknown): value is Show => SHOWS.some(show => show.value === value)
const record = (value: unknown) => (value && typeof value === 'object' ? value : {}) as Record<string, never>

/** The settings that the host keeps, as other programs have them too. The plugin reads its files, and asks it to change them. */
const HOSTED = ['avatar', 'speed', 'hideAfter'] as const

const hosted = (found: Record<string, never>): Partial<Layers['all']> => ({
  ...(typeof found.avatar === 'string' && { avatar: found.avatar }),
  ...(typeof found.you === 'string' && { you: found.you }),
  ...(COMES.some(({ value }) => value === found.comes) && { comes: String(found.comes) as Comes }),
  ...(TABLES.some(({ value }) => value === found.table) && { table: String(found.table) as Table }),
  ...(BANTER.some(({ value }) => value === found.banter) && { banter: String(found.banter) as Banter }),
  ...(typeof found.withYou === 'boolean' && { withYou: found.withYou }),
  ...(isShow(found.show) && { show: found.show }),
  ...(Object.keys(record(found.voices)).length > 0 && { voices: record(found.voices) }),
  ...(Object.keys(record(found.styles)).length > 0 && { styles: record(found.styles) }),
  ...(typeof found.speed === 'number' && { speed: found.speed }),
  ...(typeof found.hideAfter === 'number' && { hideAfter: found.hideAfter }),
})

const without = <T extends object>(settings: T) =>
  Object.fromEntries(Object.entries(settings).filter(([name]) => !HOSTED.some(kept => kept === name))) as T

/** Hands over what the plugin kept of those itself until version 0.4: for all, and for this session. Only once. */
const moveOut = async ($: EngineInterface) => {
  const id = await $.session.id()
  const saved = record(await $.store.get(SAVED)) as Partial<Controls>
  const chosen = record(await $.store.get(OWN))
  const worn = record(await $.store.get(OWN_AVATARS)) as Record<string, string>
  const own = (chosen[id] ?? (worn[id] ? { avatar: worn[id] } : {})) as Partial<Controls>
  const pick = (from: Partial<Controls>) =>
    Object.fromEntries(HOSTED.filter(name => from[name] !== undefined).map(name => [name, from[name]]))
  const all = pick(saved)
  // The avatar of all sessions was in a file as well, which the host has taken over; 'none' says nothing.
  const { avatar: usual } = hosted(record(await readFile($, 'choices/all')))
  if (usual !== undefined || all.avatar === 'none') delete all.avatar
  if (Object.keys(all).length > 0 && !(await askHost($, { cmd: 'choose', scope: 'all', ...all }))) return
  if (Object.keys(pick(saved)).length > 0) await $.store.set(SAVED, without(saved))
  const mine = pick(own)
  if (Object.keys(mine).length === 0) return
  if (await askHost($, { cmd: 'choose', ...mine })) await $.store.set(OWN, { ...chosen, [id]: without(own) })
}

/** Reads both layers afresh: other sessions and the avatars' own menus change them as well. */
const refresh = async ($: EngineInterface) => {
  const id = await $.session.id()
  const saved = record(await $.store.get(SAVED)) as Partial<Controls> & { isThinkingAloud?: boolean }
  // Before 'aloud' there was an on and off switch.
  if (!saved.aloud && saved.isThinkingAloud) saved.aloud = 'every'
  const next: Layers = {
    all: { ...DEFAULTS, show: 'both', voices: {}, ...without(saved), ...hosted(record(await readFile($, 'choices/all'))) },
    own: {
      ...without((record(await $.store.get(OWN))[id] ?? {}) as Partial<Controls>),
      ...hosted(record(await readFile($, `choices/${id}`))),
    },
  }
  // Connected, the host says so itself, and how far it is.
  const { listensWith } = record(await readFile($, 'choices/all')) as { listensWith?: string }
  if (!child && listensWith) await update($, listener, () => ({ with: listensWith, status: 'none' }) as Listener)
  if (JSON.stringify(next) !== JSON.stringify(await read($, layers))) await update($, layers, () => next)
  const { show: _, voices: __, styles: ___, you: ____, table: _____, comes: ______, withYou: _______, banter: ________, ...now } = { ...next.all, ...next.own }
  if (JSON.stringify(now) !== JSON.stringify(await read($, controls))) await update($, controls, () => now)
}

/** Changes settings for this session only, or for all that have no choice of their own. */
const change = async ($: EngineInterface, part: Partial<Controls>, to: Scope = 'session') => {
  if (to === 'all') await $.store.set(SAVED, { ...without(DEFAULTS), ...record(await $.store.get(SAVED)), ...part })
  else {
    const id = await $.session.id()
    const own = record(await $.store.get(OWN)) as Record<string, Partial<Controls>>
    const others = Object.entries(own).filter(([other]) => other !== id)
    await $.store.set(OWN, Object.fromEntries([...others.slice(-199), [id, { ...own[id], ...part }]]))
  }
  await refresh($)
}

/** Another voice for an avatar; '' is his own. He tries it at once if he is here and it counts for him. */
const pickVoice = async ($: EngineInterface, avatar: Avatar, voice: string, to: Scope) => {
  if (!(await askHost($, { cmd: 'choose', scope: to, voice, of: avatar.id }))) return
  const { own } = await read($, layers)
  if ((await wornAvatar($))?.id === avatar.id && (to === 'session' || own.voices?.[avatar.id] === undefined)) await tryVoice($)
}

/** This session follows the settings of all sessions again. */
const forgetOwn = async ($: EngineInterface) => {
  await $.store.set(OWN, { ...record(await $.store.get(OWN)), [await $.session.id()]: {} })
  await askHost($, { cmd: 'reset' })
  await refresh($)
  await act($, 'idle') // it may be on or off now
}

const tryVoice = async ($: EngineInterface) => {
  await hush($)
  const line = await lineFor($, 'voice')
  await say($, line?.say ?? 'This is how I sound now.', round, line?.mood)
}

const toggleSettings = async ($: EngineInterface) => {
  if ((await $.ui.panes()).some(({ id }) => id === PANE)) return $.ui.close({ id: PANE })
  await refresh($)
  await update($, scope, () => 'session')
  await $.ui.open({ id: PANE, title: 'Prattlings', focus: true, closeOnEscape: true })
}

const pickAvatar = async ($: EngineInterface, picked: string, to: Scope = 'session') => {
  if (picked === OFF) return pickMode($, OFF, to)
  const heard = (await read($, controls)).avatar
  await hush($)
  const { all, own } = await read($, layers)
  if (to === 'all' ? all.isMuted : (own.isMuted ?? all.isMuted)) await change($, { isMuted: false }, to) // who picks somebody wants to hear him
  if (!(await askHost($, { cmd: 'choose', scope: to, avatar: picked }))) return
  // Chosen for all, while this session has a choice of its own: nothing changes here.
  if (to === 'all' && (await read($, controls)).avatar === heard) return
  if ((await read($, controls)).isMuted) return
  if (!(await wornAvatar($))) return say($, 'This is how I sound now.')
  await act($, 'hello') // also when he is the same: he may have been hidden
  const hello = await lineFor($, 'hello')
  if (hello) await say($, hello.say, round, hello.mood)
}

const pickMode = async ($: EngineInterface, mode: string, to: Scope = 'session') => {
  await hush($)
  const wasMuted = (await read($, controls)).isMuted
  await change($, { isMuted: mode === OFF, ...(mode !== OFF && { hasHaiku: mode === 'haiku' }) }, to)
  const { isMuted } = await read($, controls)
  if (isMuted !== wasMuted) await act($, isMuted ? 'idle' : 'hello') // the avatar goes and comes with the voice
}

/** An avatar's own voices first, then all others. */
const voicesOf = ({ voice, human, mumble = 'Mumbling' }: Avatar) => {
  const named = (id: string) => PLAIN_VOICES.find(({ value }) => value === `${PLAIN}${id}`)?.label.replace('Voice: ', '') ?? id
  const own = voice === BLEEP ? mumble : named(voice)
  return [
    { value: '', label: own },
    ...(voice === BLEEP ? [] : [{ value: BLEEP, label: mumble }]),
    ...(human && human !== voice ? [{ value: human, label: `Human: ${named(human)}` }] : []),
    ...PLAIN_VOICES.map(({ value }) => value.slice(PLAIN.length))
      .filter(id => ![BLEEP, voice, human].includes(id))
      .map(id => ({ value: id, label: named(id) })),
  ]
}

export const register: Register = (on, options) => {
  speed = Number(options.speed ?? 1)
  plainVoice = String(options.voice || plainVoice)
  hasThinkingFeatures = options.thinkingFeatures === true
  folderOption = String(options.speechFolder ?? folderOption)

  on('session.start', async ($, e, next) => {
    const started = await next(e)
    await moveOut($).catch(error => note($, `old settings: ${error}`))
    await refresh($)
    await findAvatars($)
    await act($, 'hello', await isHostOld($)) // also a session that is off
    const summaries = await $.settings.read({ key: 'showThinkingSummaries' })
    await update($, hasSummaries, () => summaries === true)
    return started
  })

  on('session.end', async ($, e, next) => {
    // A reload of the plugin is no end: he would only leave and come straight back.
    if (e.reason !== 'unload') await send($, { cmd: 'close' }, e.sessionId)
    return next(e)
  })

  on('prompt.submit', async ($, e, next) => {
    if (!e.isMeta) await heed($, e.text)
    return next(e)
  })

  on('turn.step', async function* ($, e, next) {
    const mine = round
    const isMain = e.agentId === undefined
    // Also turns that nobody asked for, such as the one after a background task; and agents at work.
    const doing = isMain ? 'working' : told.doing === 'background' ? 'background' : undefined
    if (doing && (told.doing !== doing || (await $.clock.now()) - told.at > TELL_EVERY)) aside($, act($, doing))
    if (isMain && e.index === 0) {
      thinking = ''
      fresh = ''
      hasNote = false
      said = []
      nextThoughtAt = (await $.clock.now()) + THOUGHT_FIRST
    }
    let opening = ''
    let wasThinking = false
    /** Text before a tool call is a line between steps, not the answer. */
    const speakNote = async () => {
      const text = opening.trim()
      const isFirst = owesReply
      if (!text || mine !== round) return
      opening = ''
      owesReply = false
      const { aloud, hasHaiku } = { ...DEFAULTS, ...(await read($, controls)) }
      if (aloud === 'every' || isFirst) {
        // Spoken as written, so there is nobody to judge it: in the background it is not critical.
        if ((await occasion($)) !== 'speak') return
      }
      if (aloud === 'every') {
        return sayWritten($, clean(text), mine, isFirst ? 'start' : 'aside', isFirst ? undefined : 'thought')
      }
      if (isFirst) {
        // The first words to the person go straight to the voice, whatever the choice.
        said.push(withoutSummary(text))
        return sayWritten($, withoutSummary(text), mine, 'start')
      }
      if (aloud !== 'haiku' || !hasHaiku) return
      fresh = `${fresh}\n${text}`.slice(-6000)
      hasNote = true
      return ponder($)
    }
    const stream = next(e)
    for await (const chunk of stream) {
      yield chunk
      if (!isMain) continue
      if (chunk.kind === 'text') {
        if (wasThinking && opening) opening += '\n'
        opening += chunk.text
      }
      wasThinking = chunk.kind === 'thinking'
      if (chunk.kind === 'tool') aside($, speakNote())
      if (chunk.kind === 'thinking') {
        thinking = (thinking + chunk.text).slice(-6000)
        fresh = (fresh + chunk.text).slice(-6000)
        if (hasThinkingFeatures) aside($, ponder($))
        // Lines written between steps can arrive as thinking; real thinking arrives with no text.
        else opening += chunk.text
      }
    }
    const result = await stream.result
    const isAnswer = isMain && result.stopReason !== null && result.toolUses.length === 0
    if (isAnswer) {
      owesReply = false
      aside($, act($, 'idle'))
    }
    if (isAnswer && result.answer.trim() && mine === round) {
      await update($, lastReply, () => result.answer)
      aside($, speakReply($, result.answer))
    } else if (isMain && result.toolUses.length > 0) {
      aside($, speakNote())
    }
    return result
  })

  on('turn.complete', ($, e, next) => {
    if (e.agentId === undefined && e.isAborted) aside($, hush($))
    if (e.agentId === undefined && e.reason !== 'answer') aside($, act($, e.isAborted ? 'idle' : 'worried'))
    return next(e)
  })

  on('classic.Stop', async ($, e, next) => {
    const stopped = await next(e)
    if (e.background_tasks?.length) await act($, 'background')
    return stopped
  })

  // A question or a permission prompt always waits on the person, so it needs no judging.
  on('tool.call', { tool: 'AskUserQuestion' }, async ($, e, next) => {
    if (e.agentId === undefined) aside($, sayWaiting($, clean(e.questions.map(({ question }) => question).join('\n'))))
    isAsking = true
    if (e.agentId === undefined) aside($, act($, 'curious'))
    try {
      return await next(e)
    } finally {
      isAsking = false
      if (e.agentId === undefined) aside($, act($, 'working'))
    }
  })

  on('session.state', ($, e, next) => {
    if (e.waitingFor === 'permission prompt' && !isAsking) {
      aside($, act($, 'curious'))
      aside($, sayPermission($))
    }
    return next(e)
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    if (e.props.hasSurvey) return next(e)
    const { isMuted, hasHaiku, avatar } = { ...DEFAULTS, ...(await read($, controls)) }
    const speaking = await read($, isSpeaking)
    const reply = await read($, lastReply)
    const known = (await read($, avatars)).filter(({ isPerson }) => !isPerson)
    const { Box, Button, Select } = $.ui.resolve(e)

    return (
      <Box flexDirection="column">
        {await next(e)}
        <Box gap="md" alignItems="center" justifyContent="space-between" width="100%">
          <Box gap="md" rowGap="xs" alignItems="center" flexWrap="wrap" flexShrink={1}>
            <Select
              key="mode"
              label={LABELS.replies}
              options={MODES}
              value={isMuted ? 'off' : hasHaiku ? 'haiku' : 'voice'}
              onSelect={mode => pickMode($, mode)}
            />
            <Select
              key="avatar"
              label={LABELS.avatar}
              options={[{ value: OFF, label: 'Off' }, ...known.map(({ id, name }) => ({ value: id, label: name })), ...PLAIN_VOICES]}
              value={isMuted ? OFF : known.some(({ id }) => id === avatar) || avatar.startsWith(PLAIN) ? avatar : `${PLAIN}${plainVoice}`}
              onSelect={picked => pickAvatar($, picked)}
            />
            <Button key="settings" label={WORDS.settings} onPress={() => toggleSettings($)}>
              {LABELS.settings}
            </Button>
          </Box>
          {speaking ? (
            <Button key="stop" label={WORDS.stop} onPress={() => hush($)}>
              {LABELS.stop}
            </Button>
          ) : (
            !isMuted && reply !== '' && (
              <Button key="read" label={WORDS.read} onPress={() => say($, clean(reply))}>
                {LABELS.read}
              </Button>
            )
          )}
        </Box>
      </Box>
    )
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { all, own } = await read($, layers)
    const to = await read($, scope)
    const now = to === 'all' ? all : { ...all, ...own, voices: { ...all.voices, ...own.voices }, styles: { ...all.styles, ...own.styles } }
    const { isMuted, hasHaiku, hasReasons, aloud, presence, avatar } = now
    const everybody = await read($, avatars)
    const known = everybody.filter(({ isPerson }) => !isPerson)
    const people = everybody.filter(({ isPerson }) => isPerson)
    const you = all.you === undefined ? people[0] : people.find(({ id }) => id === all.you)
    const { show, voices, styles = {} } = now
    const summaries = await read($, hasSummaries)
    const listening = await read($, listener)
    const worn = known.find(({ id }) => id === avatar)
    const modelOf = (id: string | undefined) => MODELS.find(({ value }) => value === id) ?? MODELS[0]!
    const answering = modelOf(now.answerModel)
    const thinkingBy = modelOf(now.thoughtModel)
    const rate = now.speed ?? speed
    const rates = SPEEDS.includes(rate) ? SPEEDS : [...SPEEDS, rate].sort((a, b) => a - b)
    const characters = known.map(({ id, name }) => ({ value: id, label: name }))
    const plain = `${PLAIN}${plainVoice}`
    const { Box, Button, Select, Text } = $.ui.resolve(e)

    const heading = (text: string) => (
      <Text size="heading" weight="semibold">
        {text}
      </Text>
    )
    const about = (text: string, ...keys: (keyof Layers['all'])[]) => {
      const isOwn = keys.some(key => own[key] !== undefined)
      const whose = !isOwn ? '' : to === 'all' ? 'This session has its own setting. ' : 'Set for this session. '
      return whose || text ? (
        <Text size="footnote" dimColor>
          {whose + text}
        </Text>
      ) : undefined
    }

    /** The ways an avatar was drawn, when there are several. */
    const styleOf = ({ id, styles: drawn }: Avatar, picked: Record<string, string>, to: Scope, key = 'style') =>
      drawn && (
        <Select
          key={key}
          label="Style"
          options={drawn.map(name => ({ value: name, label: name.charAt(0).toUpperCase() + name.slice(1) }))}
          value={drawn.find(name => name === picked[id]) ?? drawn[0]!}
          onSelect={style => askHost($, { cmd: 'choose', scope: to, style, of: id })}
        />
      )

    return (
      <Box flexDirection="column" gap="lg" padding="md">
        <Box flexDirection="column" gap="xs">
          <Box gap="xs">
            {([['session', 'This session'], ['all', 'Global']] as const).map(([value, label]) => (
              <Button
                key={`scope-${value}`}
                label={label}
                variant={to === value ? 'primary' : 'secondary'}
                onPress={() => update($, scope, () => value)}
              />
            ))}
          </Box>
          {about(
            to === 'all'
              ? 'For every session, open or new, that has no setting of its own.'
              : 'Changes here count for this session only. Everything else follows Global.',
          )}
          {to === 'session' && Object.keys(own).length > 0 && (
            <Button key="forget" label="Reset to global" onPress={() => forgetOwn($)} />
          )}
        </Box>
        <Box flexDirection="column" gap="md">
          {heading('What you hear')}
          <Box flexDirection="column" gap="xs">
            <Select
              key="mode"
              label={WORDS.replies}
              options={MODES}
              value={isMuted ? 'off' : hasHaiku ? 'haiku' : 'voice'}
              onSelect={mode => pickMode($, mode, to)}
            />
            {about('Off: no voice and no avatar. Smart: a Claude model shortens each answer and skips what is not for you, which uses credits. Basic is free: short answers in full, long ones only their first sentence and question.', 'isMuted', 'hasHaiku')}
          </Box>
          {!isMuted && (
            <Box flexDirection="column" gap="xs">
              <Select
                key="aloud"
                label={WORDS.aloud}
                options={hasHaiku ? ALOUD : ALOUD.filter(({ value }) => value !== 'haiku')}
                value={aloud === 'haiku' && !hasHaiku ? 'off' : aloud}
                onSelect={async picked => {
                  thought.abort()
                  await change($, { aloud: picked as Aloud }, to)
                }}
              />
              {about(`The lines Claude writes while it works. ${hasHaiku ? 'Smart: only those worth hearing.' : 'All: every one of them.'}`, 'aloud')}
            </Box>
          )}
          {!isMuted && (
            <Box flexDirection="column" gap="xs">
              <Select
                key="presence"
                label={WORDS.presence}
                options={hasHaiku ? PRESENCE : PRESENCE.filter(({ value }) => value !== 'critical')}
                value={presence === 'critical' && !hasHaiku ? 'always' : presence}
                onSelect={picked => change($, { presence: picked as Presence }, to)}
              />
              {about(
                `${hasHaiku ? 'Critical: while you look at something else, only what matters. ' : ''}Away: only while you look at something else. Front: only while this session is in view.`,
                'presence',
              )}
            </Box>
          )}
        </Box>
        {!isMuted && hasHaiku && (
          <Box flexDirection="column" gap="md">
            {heading('Models for Smart')}
            <Box flexDirection="column" gap="xs">
              <Select
                key="answer-model"
                label="Answers"
                options={MODELS.map(({ value, label }) => ({ value, label }))}
                value={answering.value}
                onSelect={answerModel => change($, { answerModel }, to)}
              />
              {about(answering.about, 'answerModel')}
            </Box>
            {aloud === 'haiku' && (
              <Box flexDirection="column" gap="xs">
                <Select
                  key="thought-model"
                  label="Thoughts"
                  options={MODELS.map(({ value, label }) => ({ value, label }))}
                  value={thinkingBy.value}
                  onSelect={thoughtModel => change($, { thoughtModel }, to)}
                />
                {about(`${thinkingBy.about} Thoughts can come many times in one answer.`, 'thoughtModel')}
              </Box>
            )}
          </Box>
        )}
        <Box flexDirection="column" gap="md">
          {heading('Who speaks')}
          <Select
            key="avatar"
            label={WORDS.avatar}
            options={[{ value: OFF, label: 'Off' }, { value: 'none', label: 'None, just a voice' }, ...characters]}
            value={isMuted ? OFF : worn ? worn.id : 'none'}
            onSelect={picked => pickAvatar($, picked === 'none' ? plain : picked, to)}
          />
          {about('', 'avatar')}
          {worn && styleOf(worn, styles, to)}
          {worn?.styles && about('', 'styles')}
          {worn ? (
            <Select
              key="voice"
              label="Voice"
              options={voicesOf(worn)}
              value={voices[worn.id] ?? ''}
              onSelect={picked => pickVoice($, worn, picked, to)}
            />
          ) : (
            <Select
              key="voice"
              label="Voice"
              options={PLAIN_VOICES.map(({ value, label }) => ({ value, label: label.replace('Voice: ', '') }))}
              value={avatar.startsWith(PLAIN) ? avatar : plain}
              onSelect={picked => pickAvatar($, picked, to)}
            />
          )}
          {about('', 'voices')}
          <Select
            key="speed"
            label="Speed"
            options={rates.map(value => ({ value: String(value), label: value === 1 ? 'Normal' : `${value}×` }))}
            value={String(rate)}
            onSelect={async picked => {
              await askHost($, { cmd: 'choose', scope: to, speed: Number(picked) })
              await tryVoice($)
            }}
          />
          {about('', 'speed')}
          {worn && (
            <Box flexDirection="column" gap="xs">
              <Select key="show" label="Show" options={SHOWS} value={show} onSelect={show => askHost($, { cmd: 'choose', scope: to, show })} />
              {about('Silent thoughts: answers are spoken, thoughts only appear in a bubble. Right-click the avatar for his size and place.', 'show')}
              <Select
                key="hide"
                label="Hides"
                options={HIDES}
                value={String(now.hideAfter ?? HIDE_AFTER)}
                onSelect={async picked => {
                  await askHost($, { cmd: 'choose', scope: to, hideAfter: Number(picked) })
                  await act($, 'idle')
                }}
              />
              {about('When nothing happens in the session. He comes back by himself when something does.', 'hideAfter')}
            </Box>
          )}
        </Box>
        <Box flexDirection="column" gap="md">
          {heading('Among themselves')}
          <Box flexDirection="column" gap="xs">
            <Select
              key="banter"
              label="Banter"
              options={BANTER}
              value={all.banter ?? 'off'}
              onSelect={banter => askHost($, { cmd: 'choose', scope: 'all', banter })}
            />
            <Text size="footnote" dimColor>
              For all sessions. Idle avatars chat with each other, and one who is alone mutters. They stop as soon as Claude works or speaks, or you talk to one of them. It uses no credits.
            </Text>
          </Box>
        </Box>
        <Box flexDirection="column" gap="md">
          {heading('You')}
          <Select
            key="you"
            label="You"
            options={[{ value: 'none', label: 'No avatar' }, ...people.map(({ id, name }) => ({ value: id, label: name }))]}
            value={you?.id ?? 'none'}
            onSelect={you => askHost($, { cmd: 'choose', scope: 'all', you })}
          />
          {you && to === 'session' && (
            <Select
              key="with-you"
              label="In this session"
              options={WITH_YOU}
              value={own.withYou === false ? 'off' : 'on'}
              onSelect={picked => askHost($, { cmd: 'choose', scope: 'session', withYou: picked === 'on' })}
            />
          )}
          {you && styleOf(you, all.styles ?? {}, 'all', 'your-style')}
          {you && (
            <Select
              key="comes"
              label="Comes up"
              options={COMES}
              value={all.comes ?? 'speaking'}
              onSelect={comes => askHost($, { cmd: 'choose', scope: 'all', comes })}
            />
          )}
          {you && (
            <Select
              key="table"
              label="Sits"
              options={TABLES}
              value={all.table ?? 'apart'}
              onSelect={table => askHost($, { cmd: 'choose', scope: 'all', table })}
            />
          )}
          <Text size="footnote" dimColor>
            {people.length > 0
              ? `For all sessions${you && to === 'session' ? ', except "In this session"' : ''}. Your avatar shows what you say, across from the one you talk to. Across the screen, one of you may need a megaphone.`
              : 'Ask Claude for one: "Make an avatar of me", with a picture or a description.'}
          </Text>
        </Box>
        <Box flexDirection="column" gap="md">
          {heading('Talking to Claude')}
          <Box flexDirection="column" gap="xs">
            <Select
              key="listens"
              label="Listens with"
              options={LISTENS}
              value={listening.with}
              onSelect={listensWith => askHost($, { cmd: 'choose', scope: 'all', listensWith })}
            />
            <Text size="footnote" dimColor>
              {`For all sessions. ${
                listening.status === 'fetching'
                  ? `Being fetched: ${Math.round((listening.done ?? 0) * 100)} %.`
                  : listening.status === 'failed'
                    ? `It could not be fetched: ${listening.message ?? 'choose it again to retry'}`
                    : listening.status === 'ready'
                      ? `Click ${worn?.name ?? 'an avatar'} and speak. A pause finishes. End with "ignore that" or right-click him to throw it away. Shift and click teases him.`
                      : Object.values(LISTENS_ABOUT).join(' ')
              }`}
            </Text>
          </Box>
          {listening.with !== 'none' && (
            <Box flexDirection="column" gap="xs">
              <Select
                key="called"
                label="Comes when called"
                options={CALLED}
                value={(listening.names ?? 'off') === 'off' ? 'off' : 'on'}
                onSelect={picked => askHost($, { cmd: 'choose', scope: 'all', comesWhenCalled: picked === 'on' })}
              />
              <Text size="footnote" dimColor>
                {CALLED_ABOUT[listening.names ?? 'off'].replace('NAME', worn?.name ?? 'Baron Soot') +
                  (worn?.nicknames?.length ? ` ${worn.name} also comes to ${worn.nicknames.map(name => `"${name}"`).join(' and ')}.` : '')}
              </Text>
            </Box>
          )}
          {listening.with !== 'none' && (
            <Box flexDirection="column" gap="xs">
              <Select
                key="when-heard"
                label="When heard"
                options={WHEN_HEARD}
                value={now.whenHeard ?? 'fill'}
                onSelect={async picked => {
                  await change($, { whenHeard: picked as WhenHeard }, to)
                  await act($, 'idle')
                }}
              />
              {about('Fill in: your words go into the message box. Send: they go to Claude after half a second, unless you click him.', 'whenHeard')}
            </Box>
          )}
        </Box>
        {hasThinkingFeatures && !isMuted && hasHaiku && (
          <Box gap="sm" flexWrap="wrap">
            <Button
              key="reasons"
              label={hasReasons ? 'Reasons: on' : 'Reasons: off'}
              onPress={() => change($, { hasReasons: !hasReasons }, to)}
            />
            <Button
              key="summaries"
              label={summaries ? 'Thinking text: on' : 'Thinking text: off'}
              onPress={() => toggleSummaries($)}
            />
          </Box>
        )}
        <Box gap="sm">
          {!isMuted && <Button key="try" label="Try the voice" onPress={() => tryVoice($)} />}
          <Button key="done" label="Done" variant="primary" onPress={() => $.ui.close({ id: PANE })} />
        </Box>
      </Box>
    )
  })
}
