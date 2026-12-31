/** What happens to the lines Claude writes between steps. */
export type Aloud = 'off' | 'every' | 'haiku'

/**
 * When to speak, by where the Claude window is. 'critical': always while it is in front, and
 * otherwise only what Haiku finds critical.
 */
export type Presence = 'always' | 'critical' | 'background' | 'front'

/** Whether an avatar is heard, read, or both; 'silent thoughts' are read only, answers are both. */
export type Show = 'both' | 'voice' | 'bubbles' | 'silent thoughts'

/** Into the message box, or to Claude at once. */
export type WhenHeard = 'fill' | 'send'

/** The model that turns speech into text, for all sessions, and whether it can be used yet. */
export type Listener = { with: string; status: 'none' | 'fetching' | 'ready' | 'failed'; done?: number | null; message?: string | null; names?: 'off' | 'fetching' | 'ready' | 'failed' }

export type Line = { say: string; mood?: string }

export type LineFor = 'hello' | 'permission' | 'voice' | 'start' | 'aside' | 'answer'

export type Avatar = {
  id: string
  name: string
  folder: string
  voice: string
  /** What he comes to when he is called, besides his name. */
  nicknames?: readonly string[]
  /** A Kokoro voice that suits him, and what his mumbling is called. */
  human?: string
  mumble?: string
  /** He stands for the person, and speaks for nobody. */
  isPerson?: boolean
  /** The ways he was drawn, the usual one first; only when there are several. */
  styles?: readonly string[]
  /** His character, in a sentence or two, for Haiku. */
  manner?: string
  /** How he would say what Claude wrote, to show Haiku. */
  examples?: readonly { claude: string; says: string }[]
  /**
   * What he says when he is chosen, when Claude needs permission, and to try a voice; and before
   * words of Claude's that are spoken as written: the first of a turn, one in between, an answer.
   */
  lines?: Partial<Record<LineFor, readonly Line[]>>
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
  /** The models that word answers and judge thoughts; without them, Haiku. */
  answerModel?: string
  thoughtModel?: string
  /** Minutes without anything happening until the avatar hides; 0 is never. */
  hideAfter?: number
  /** What becomes of the words that the person says to the avatar; without it, they are filled in. */
  whenHeard?: WhenHeard
  /** Speaking speed; without it, the one in the plugin's settings. */
  speed?: number
}

/** What the avatars' own menus change too, so it lives in files in the speech folder. A voice '' is the avatar's own, a style '' his usual one. `you` is the person's avatar, for all sessions: without it, the first there is; `withYou` is false in a session that he stays away from. */
export type Shown = { show: Show; voices: Record<string, string>; styles?: Record<string, string>; you?: string; table?: Table; comes?: Comes; withYou?: boolean; banter?: Banter }

/** Whether idle avatars chat with each other, for all sessions; without it, they do not. */
export type Banter = 'off' | 'sometimes' | 'often' | 'silent'

/** When the person's avatar comes up: when he speaks, also when somebody else does, or always. */
export type Comes = 'speaking' | 'spoken to' | 'always'

/** How far apart the person's avatar and the other one sit. */
export type Table = 'apart' | 'conference' | 'dinner' | 'podcast' | 'beside'

/** The settings of all sessions, and what this session chose for itself on top of them. */
export type Layers = { all: Controls & Shown; own: Partial<Controls & Shown> }

export type Scope = 'session' | 'all'

declare module 'claude-code' {
  interface PluginState {
    'prattlings': { controls: Controls; isSpeaking: boolean; lastReply: string; hasSummaries: boolean; avatars: Avatar[]; layers: Layers; scope: Scope; listener: Listener }
  }
}
