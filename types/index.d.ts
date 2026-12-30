/** What happens to the lines Claude writes between steps. */
export type Aloud = 'off' | 'every' | 'haiku'

/**
 * When to speak, by where the Claude window is. 'critical': always while it is in front, and
 * otherwise only what Haiku finds critical.
 */
export type Presence = 'always' | 'critical' | 'background' | 'front'

export type Avatar = {
  id: string
  name: string
  folder: string
  voice: string
  bleep?: Record<string, number>
}

export type Controls = {
  isMuted: boolean
  /** Off: no Haiku calls at all; short answers are read, long ones give their first sentence and question. */
  hasHaiku: boolean
  hasReasons: boolean
  aloud: Aloud
  presence: Presence
  /** The id of this session's avatar, or 'none'. The avatar brings its own voice. */
  avatar: string
}

declare module 'claude-code' {
  interface PluginState {
    'spoken-replies': { controls: Controls; isSpeaking: boolean; lastReply: string; hasSummaries: boolean; avatars: Avatar[]; usualAvatar: string }
  }
}
