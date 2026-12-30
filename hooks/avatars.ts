import type { Avatar, Line, LineFor } from '../types'

/** The mumbling voice; every other name is one of Kokoro's. */
export const BLEEP = 'bleep'
const VOICE = /^(bleep|[ab][fm]_[a-z]+)$/

/** As in host/choices.py. */
const STYLE = /^[a-z0-9-]{1,30}$/

const parseLines = (lines: unknown): Line[] =>
  (Array.isArray(lines) ? lines : []).flatMap(line =>
    typeof line?.say === 'string' && line.say.trim()
      ? [{ say: line.say.slice(0, 200), ...(typeof line.mood === 'string' && { mood: line.mood }) }]
      : [],
  )

const LINES: LineFor[] = ['hello', 'permission', 'voice', 'start', 'aside', 'answer']

const parseExamples = (examples: unknown) =>
  (Array.isArray(examples) ? examples : [])
    .filter(one => typeof one?.claude === 'string' && typeof one?.says === 'string')
    .slice(0, 6)
    .map(({ claude, says }) => ({ claude: claude.slice(0, 300), says: says.slice(0, 300) }))

/** Avatars are folders with an avatar.json; see avatars/README.md. The host and the talking head read the rest. */
export const parseAvatar = (id: string, folder: string, json: string): Avatar | undefined => {
  try {
    const { format, name, voice, manner, lines, human, mumble, examples, nicknames, style, styles, person } = JSON.parse(json) as Record<string, unknown>
    if (format !== 1 || typeof name !== 'string' || !name.trim()) return undefined
    const own = lines as Record<string, unknown> | undefined
    const others = Object.keys(styles && typeof styles === 'object' ? styles : {}).filter(name => STYLE.test(name))
    const isVoice = typeof voice === 'string' && VOICE.test(voice)
    return {
      id,
      name: name.trim().slice(0, 20),
      folder,
      voice: isVoice ? voice : BLEEP,
      ...(typeof manner === 'string' && manner.trim() && { manner: manner.replace(/\s+/g, ' ').trim().slice(0, 400) }),
      lines: Object.fromEntries(LINES.map(when => [when, parseLines(own?.[when])])),
      examples: parseExamples(examples),
      ...(Array.isArray(nicknames) && { nicknames: nicknames.filter(name => typeof name === 'string' && name.trim()).slice(0, 6) }),
      ...(person === true && { isPerson: true }),
      ...(others.length > 0 && { styles: [typeof style === 'string' && style ? style : 'usual', ...others] }),
      ...(typeof human === 'string' && VOICE.test(human) && { human }),
      ...(typeof mumble === 'string' && mumble.trim() && { mumble: mumble.trim().slice(0, 30) }),
    }
  } catch {
    return undefined
  }
}
