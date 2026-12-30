import type { Avatar, Line, LineFor } from '../types'

/** The mumbling voice; every other name is one of Kokoro's. */
export const BLEEP = 'bleep'
const VOICE = /^(bleep|[ab][fm]_[a-z]+)$/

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

/** Avatars are folders with an avatar.json; see avatars/README.md. The talking head checks the rest. */
export const parseAvatar = (id: string, folder: string, json: string): Avatar | undefined => {
  try {
    const { format, name, voice, bleep, manner, lines, human, mumble, examples } = JSON.parse(json) as Record<string, unknown>
    if (format !== 1 || typeof name !== 'string' || !name.trim()) return undefined
    const own = lines as Record<string, unknown> | undefined
    const isVoice = typeof voice === 'string' && VOICE.test(voice)
    const isNumbers = bleep !== null && typeof bleep === 'object' && Object.values(bleep).every(n => typeof n === 'number')
    return {
      id,
      name: name.trim().slice(0, 20),
      folder,
      voice: isVoice ? voice : BLEEP,
      ...(typeof manner === 'string' && manner.trim() && { manner: manner.replace(/\s+/g, ' ').trim().slice(0, 400) }),
      lines: Object.fromEntries(LINES.map(when => [when, parseLines(own?.[when])])),
      examples: parseExamples(examples),
      ...(typeof human === 'string' && VOICE.test(human) && { human }),
      ...(typeof mumble === 'string' && mumble.trim() && { mumble: mumble.trim().slice(0, 30) }),
      ...(isNumbers && { bleep: bleep as Record<string, number> }),
    }
  } catch {
    return undefined
  }
}
