# Architecture

Spoken replies is a Claude Code plugin with two helper programs in Python. The plugin decides *what*
is said and *when*; the speech program makes the sound; the avatar program draws the characters.

- [Overview](#overview)
- [From a reply to a voice](#from-a-reply-to-a-voice)
- [When to speak](#when-to-speak)
- [Characters](#characters)
- [Settings](#settings)
- [The speech program](#the-speech-program)
- [The avatar program](#the-avatar-program)
- [Files](#files)
- [When something fails](#when-something-fails)

## Overview

```mermaid
flowchart TB
    subgraph session["Each Code session"]
        plugin["«plugin» register.tsx<br/>what is said, and when"]
        speaker["«program» speaker.py<br/>text to sound"]
    end
    model["Claude model<br/>Haiku by default"]
    view["In view?<br/>«app» ccd_window<br/>«program» window.py"]
    subgraph shared["Shared by all sessions"]
        files[("~/.claude-speech<br/>choices and states")]
        stage[("«shared memory» Stage<br/>what is being said")]
        avatar["«program» avatar.py<br/>the characters"]
    end
    sound(["Sound"])
    desk(["Desktop"])

    plugin <-->|"words it"| model
    plugin <-->|"asks"| view
    plugin -->|"JSON lines"| speaker
    plugin -->|"what Claude is doing"| files
    speaker --> sound
    speaker -->|"sentence, letters, mouth"| stage
    files --> avatar
    stage <-->|"clicks go back"| avatar
    avatar --> desk
```

Each session has its own copy of the plugin and its own speech program. The avatar program is shared,
because the characters stand in one stack.

| Part | Responsibility |
|---|---|
| `hooks/register.tsx` | Events, what is spoken when, the button row and settings panel, the links to the programs |
| `hooks/haiku.ts` | The instructions to the model, the choice of models and their limits |
| `hooks/avatars.ts` | Reads and checks an `avatar.json` for the plugin |
| `hooks/text.ts` | Markdown to speakable text, sentence splitting |
| `hooks/layout.ts` | Reads the app's layout report: is this session the selected one? |
| `hooks/settings.ts` | Changes one line of Claude's settings (hidden feature) |
| `types/index.d.ts` | The plugin's types and its kept state |
| `speaker/speaker.py` | Text to sound with Kokoro or the mumbling voice, and playback |
| `speaker/bleep.py` | The mumbling voice: rhythm, tune and sound, with meows and purrs for cats |
| `speaker/voices.py` | Which voice an avatar has, and whether he is heard, read or both |
| `speaker/stage.py` | The shared memory |
| `speaker/avatar.py` | The characters on the desktop |
| `speaker/thing.py` | What a cat pushes off the edge: a small window that falls down the screen |
| `speaker/window.py` | Is the Claude window in front, visible, covered or minimized? |
| `speaker/sounds/`, `tools/make-sounds.py` | The noises of the avatars, and the program that makes them |
| `avatars/` | The avatars themselves: [the format](avatars/README.md) |
| `tools/art/` | Turns generated pictures into the avatars' sheets |

## From a reply to a voice

```mermaid
sequenceDiagram
    actor P as Person
    participant C as Claude Code
    participant R as register.tsx
    participant H as Claude model
    participant S as speaker.py
    participant A as avatar.py

    P->>C: message
    C->>R: prompt.submit
    R->>S: stop, then warm (loads the voice)
    R->>A: state file: working
    loop each step of the turn
        C->>R: turn.step (text as it is written)
        alt text before a tool call: a note
            Note over R: the first note goes out as written,<br/>others by the choice for Thoughts
            R->>S: say
        else text without a tool call: the answer
            R->>R: occasion(): speak, critical or silent
            opt Replies on Smart
                R->>H: last message + answer + character
                H-->>R: [feeling] sentence, one by one
            end
            R->>S: say, with feeling, avatar and session
        end
    end
    S->>S: waits for its turn (speaking.lock)
    S->>A: Stage: sentence, letters, mouth movements
    S-->>P: sound
    A-->>P: face, mouth and bubble
    C->>R: classic.Stop
    opt background tasks still run
        R->>A: state file: background
    end
```

1. A new message stops the voice and loads the speech program while Claude is thinking.
2. Text before a tool call is a *note*, and the first note is Claude's opening line. The app can hand
   notes over as thinking, so text of that kind counts too.
3. Text of a step without tool calls is the *answer*. With Smart, one call decides whether it is
   worth saying and words it; sentences are spoken as they arrive.
4. `round` is raised whenever speech is cut off. Work that finds a newer round drops what it has.

Subagents are never spoken. A question or a permission request is always worth saying, so it does
not go to the model.

## When to speak

`occasion()` decides before each thing to say: speak, stay silent, or let the model judge whether it
is critical.

```mermaid
flowchart TD
    start([something to say]) --> muted{Replies off?}
    muted -->|yes| silent([silent])
    muted -->|no| always{"When is Always, or<br/>Critical without a model?"}
    always -->|yes| speak
    always -->|no| away{"another session selected, or the<br/>window covered or minimized?"}
    away -->|"Critical: no<br/>Away: yes<br/>Front: no"| speak([speak])
    away -->|"Critical: yes"| judge([the model judges:<br/>only what is critical])
    away -->|"Away: no<br/>Front: yes"| silent
```

A session that is not selected counts the same as a hidden window. When either check fails, the
session is taken to be in view, so a fault makes the voice say more, not less.

## Characters

An avatar is data: pictures, noises and text in a folder. His personality reaches what you hear in
three ways.

| Words | Where his character comes from |
|---|---|
| Summaries, and thoughts on Smart | `inManner()` adds his `manner` and `examples` last to the instructions, so that they outweigh the plainness asked for before. The rules there keep facts, failures and questions as they are. |
| Claude's words spoken as written | `sayWritten()` puts one of his `start`, `aside` or `answer` lines in front |
| Pokes, dragging, waking, good night | The avatar program picks one of his `pokes` or `lines`; no model is involved |

Lines used lately wait until most others have had their turn.

## Settings

Every setting exists twice: for all sessions, and, where a session chose something itself, for that
session. What counts is the first laid under the second.

```mermaid
classDiagram
    direction LR
    class Layers {
        +all : Controls and Shown
        +own : part of Controls and Shown
    }
    class Controls {
        +isMuted : boolean
        +hasHaiku : boolean
        +aloud : off | every | haiku
        +presence : always | critical | background | front
        +avatar : id | "voice:" name
        +answerModel : string
        +thoughtModel : string
        +speed : number
        +hideAfter : minutes
    }
    class Shown {
        +show : both | voice | bubbles | silent thoughts
        +voices : avatar id → voice
    }
    class Avatar {
        +id : folder name
        +name : string
        +voice, human : string
        +manner : string
        +examples : claude, says
        +lines : occasion → Line[]
    }
    class Line {
        +say : string
        +mood : string
    }
    Layers *-- "2" Controls
    Layers *-- "2" Shown
    Controls --> "0..1" Avatar : avatar
    Shown --> "*" Avatar : voices
    Avatar *-- "*" Line
```

- `refresh()` reads both layers again before each answer, with each message and when the panel opens,
  so a change made in one session reaches the others.
- `Controls` are in the plugin's store. `Shown` is in files, because an avatar's right-click menu
  changes it too, and that menu belongs to another program.
- `change()`, `pickShow()` and `pickVoice()` write one layer; `forgetOwn()` empties the session's.

## The speech program

One process per session, started when first needed, gone after five idle minutes or when its input
closes. It takes one JSON object per line: `say`, `stop`, `warm` or `log`.

```mermaid
classDiagram
    direction LR
    class Speaker {
        -generation : int
        -texts : Queue
        -sounds : Queue
        +warm(voice)
        +say(message)
        +stop()
        +generate()
        +play()
    }
    class OneVoice {
        -held : bool
        +acquire(still_wanted) bool
        +release()
    }
    class Stage {
        +clicks : int
        +show(text, letters, mouth, …)
        +clear()
        +read(seen)
        +click()
    }
    class bleep {
        <<module>>
        +plan(text) grunts, letters, seconds
        +create(text, meow, purr) samples, letters, mouth
    }
    class voices {
        <<module>>
        +chosen(home, folder, usual, session) voice
        +is_heard(home, kind, session) bool
    }
    class Kokoro {
        <<library>>
        +create(text, voice, speed) samples
    }
    Speaker *-- Stage
    Speaker ..> OneVoice : one speaks at a time
    Speaker ..> bleep
    Speaker ..> voices
    Speaker ..> Kokoro : loaded when needed
```

- One thread reads the commands, one makes sound and one plays it, a sentence at a time, so that the
  first is heard while the next is made. `stop` raises `generation`, and all older work is dropped.
- `speaking.lock` makes sessions take turns. A session keeps its turn for a moment between sentences.
- The mumbling voice knows when each letter is said. For a real voice, the mouth and the letters are
  read off the loudness of the sound.
- Words that are only to be read take the same time, in silence.

## The avatar program

One process for all sessions, started by whichever needs it and kept single by `avatar.lock`.

```mermaid
classDiagram
    direction LR
    class Crowd {
        +heads : session → Head
        +order : session[]
        +stacked : bool
        +tick()
        +gather(now)
        +arrange()
        +to_front(head)
        +restack(stacked)
        +speak(line)
    }
    class Head {
        +session : string
        +look : avatar.json
        +state : doing, at, label
        +gone : 0 to 1
        +hear(content, now)
        +poke(now)
        +remark(occasion, now)
        +rest(now) bool
        +dismiss()
        +draw(now)
        +menu(event)
    }
    class Thing {
        +live(now) bool
    }
    class Stage
    class voices {
        <<module>>
    }
    Crowd *-- "*" Head : one for each session
    Crowd *-- Stage : reads what is said
    Head o-- "0..1" Thing : pushes off the edge
    Head ..> voices : menu choices
    Crowd ..> Speaker : a program for lines of their own
```

About thirty times a second `tick()` looks at the stage and lets every head live; five times a second
it reads the state files. The stage names the session, so the right head speaks and comes to the
front.

### The life of a head

```mermaid
stateDiagram-v2
    [*] --> Coming : session starts, or an avatar is chosen
    Coming --> Idle : in his place
    Idle --> Working : a message, a step
    Working --> Waiting : a question or permission
    Waiting --> Working : answered
    Working --> Idle : the answer is there
    Working --> Background : answered, tasks still run
    Background --> Working : a task is done
    Idle --> Asleep : a third of the time, 10 minutes at most
    Asleep --> Idle : clicked
    Asleep --> Working : a message
    Asleep --> Leaving : 15 minutes, or as set
    Idle --> Leaving : Send to sleep
    Leaving --> Away : off the screen
    Leaving --> Coming : something happens
    Away --> Coming : something happens, or he speaks
    Idle --> [*] : session ends, or its process is gone
    Away --> [*]
```

- Speaking is not a state of its own: a sentence brings its feeling as a face over any of these, and
  the state shows again after it.
- *Working*, *Background* and *Waiting* keep him awake, for two hours at most, or half an hour for
  *Waiting*, in case the plugin never says that it ended. During long work the plugin says so again
  every minute.
- He leaves by `sink`, `fly`, `stroll` or `bounce`, towards a side with no other screen behind it, and
  sinks when there is none. Coming is the same way backwards.
- A click while Claude is heard stops the voice: it raises a counter in the shared memory. Any other
  click is a poke.

## Files

All are in the speech folder, `~/.claude-speech` unless set otherwise.

| File | Written by | Holds |
|---|---|---|
| `avatar-now-<session>.json` | plugin | What Claude is doing, since when, the avatar's folder, the name of the project's folder for his menu, the process, and when he hides |
| `avatar-own-<session>.json` | plugin, avatar | The session's own voices and way to show; forgotten after 90 days |
| `avatar-voices.json`, `avatar-show.json` | plugin | The same for all sessions |
| `avatar-usual.json` | plugin, avatar | The avatar of all sessions |
| `avatar-place.json` | avatar | Place, size and options of the stack, and of each head when split |
| `avatar-hidden.json` | plugin, avatar | Whether all are hidden |
| `avatar.lock`, `speaking.lock` | programs | One avatar program; one voice at a time |
| `speech.log` | speaker, avatar | Timings and faults, never what was said; starts over at 200 KB |

The other settings are in the plugin's store, kept by Claude Code. What is being said is only ever in
the shared memory `SpokenRepliesStage`, 64 KB that vanish with the programs.

## When something fails

Speech is an extra, so nothing here may hurt a reply.

| Fault | What happens |
|---|---|
| The chosen model cannot be reached | Haiku words the answer |
| Haiku cannot be reached either | The answer's own first sentence and closing question are spoken |
| The speech program ends | It is started once more; then a single notice, and silence |
| One sentence cannot be spoken | It is logged, and the next one is spoken |
| An `avatar.json` is wrong | It is logged with the reason, and he is not shown |
| Work outlives the plugin, as in a reload | `aside()` logs it |
| A game or film fills the screen | The avatars hide until it ends |
