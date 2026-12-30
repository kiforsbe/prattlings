/** What happens to the lines Claude writes between steps. */
export type Aloud = 'off' | 'every' | 'haiku'

/**
 * When to speak, by where the Claude window is. 'critical': always while it is in front, and
 * otherwise only what Haiku finds critical.
 */
export type Presence = 'always' | 'critical' | 'background' | 'front'

export type Controls = {
  isMuted: boolean
  /** Off: no Haiku calls at all; short answers are read, long ones give their first sentence and question. */
  hasHaiku: boolean
  hasReasons: boolean
  aloud: Aloud
  presence: Presence
  voice: string
}

declare module 'claude-code' {
  interface PluginState {
    'spoken-replies': { controls: Controls; isSpeaking: boolean; lastReply: string; hasSummaries: boolean }
  }
}
