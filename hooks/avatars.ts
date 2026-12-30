import type { Avatar } from '../types'

/** The mumbling voice; every other name is one of Kokoro's. */
export const BLEEP = 'bleep'

/** Avatars are folders with an avatar.json; see avatars/README.md. The talking head checks the rest. */
export const parseAvatar = (id: string, folder: string, json: string): Avatar | undefined => {
  try {
    const { format, name, voice, bleep } = JSON.parse(json) as Record<string, unknown>
    if (format !== 1 || typeof name !== 'string' || !name.trim()) return undefined
    const isVoice = typeof voice === 'string' && /^(bleep|[ab][fm]_[a-z]+)$/.test(voice)
    const isNumbers = bleep !== null && typeof bleep === 'object' && Object.values(bleep).every(n => typeof n === 'number')
    return {
      id,
      name: name.trim().slice(0, 20),
      folder,
      voice: isVoice ? voice : BLEEP,
      ...(isNumbers && { bleep: bleep as Record<string, number> }),
    }
  } catch {
    return undefined
  }
}
