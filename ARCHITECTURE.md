# Architecture

Prattlings is a Claude Code plugin with two helper programs in Python. The plugin decides *what*
is said and *when*; the host speaks, for all sessions together; the avatar program draws the
characters. The host does not depend on Claude: [other programs can use it too](docs/CLIENTS.md).
[A proposal](docs/proposals/shared-host.md) tells why it is so, and what may come next.

- [Overview](#overview)
- [From a reply to a voice](#from-a-reply-to-a-voice)
- [When to speak](#when-to-speak)
- [Characters](#characters)
- [Settings](#settings)
- [The host](#the-host)
- [Listening](#listening)
- [The avatar program](#the-avatar-program)
- [Files](#files)
- [When something fails](#when-something-fails)

## Overview

```mermaid
flowchart TB
    subgraph session["Each Code session"]
        plugin["«plugin» register.tsx<br/>what is said, and when"]
        relay["«relay» connect.py<br/>keeps the connection"]
    end
    model["Claude model<br/>Haiku by default"]
    view["In view?<br/>«app» ccd_window<br/>«program» window.py"]
    subgraph shared["Shared by all sessions"]
        host["«program» host.py<br/>sessions, turns, text to sound"]
        files[("~/.claude-speech<br/>what was chosen")]
        avatar["«program» avatar.py<br/>the characters"]
    end
    sound(["Sound"])
    desk(["Desktop"])

    plugin <-->|"words it"| model
    plugin <-->|"asks"| view
    plugin <-->|"JSON lines"| relay
    relay <-->|"local web service"| host
    files -->|"read only"| plugin
    host <--> files
    host --> sound
    host -->|"what goes on, sentence, mouth"| avatar
    avatar -->|"pokes, clicks, menu"| host
    avatar --> desk
```

Each session has its own copy of the plugin, and a small relay because a plugin cannot hold a
connection itself. The host and the avatar program are shared: there is one voice model, one queue and
one stack of characters.

The folders follow that: `host/` knows nothing of Claude, and what only the plugin needs is in
`claude/`. Claude Code expects `hooks/`, `types/` and `.claude-plugin/` where they are.

| Part | Responsibility |
|---|---|
| `hooks/register.tsx` | Events, what is spoken when, the button row and settings panel, the links to the programs |
| `hooks/haiku.ts` | The instructions to the model, the choice of models and their limits |
| `hooks/avatars.ts` | Reads and checks an `avatar.json` for the plugin |
| `hooks/text.ts` | Markdown to speakable text, sentence splitting |
| `hooks/layout.ts` | Reads the app's layout report: is this session the selected one? |
| `hooks/settings.ts` | Changes one line of Claude's settings (hidden feature) |
| `types/index.d.ts` | The plugin's types and its kept state |
| `claude/connect.py` | The relay: from the plugin to the host and back |
| `claude/window.py` | Is the Claude window in front, visible, covered or minimized? |
| `host/host.py` | The clients and their sessions, what they can ask for, making and playing sound |
| `host/web.py` | The web service, and who may use it |
| `host/banter.py`, `host/banter.json` | What idle avatars say to each other: when, and the scenes that all of them know |
| `host/turns.py` | The queue: whose turn it is |
| `host/sessions.py` | One session: its avatar or voice, its settings and what goes on |
| `host/looks.py` | Reads an `avatar.json` for the host |
| `host/speech.py`, `host/bleep.py` | Text to sound: with Kokoro, or by mumbling, with meows and purrs for cats |
| `host/choices.py` | What the person chose, for all sessions and for each |
| `host/voices.py` | The names of the voices |
| `host/screen.py` | The line to `avatar.py`, which the host starts and ends |
| `host/avatar.py`, `head.py`, `figure.py` | The characters on the desktop |
| `host/you.py` | The avatar of the person: across from the one spoken to, with the person's words |
| `host/pictures.py` | Scales the pictures, which are drawn at double size, to the size he has on the desktop |
| `host/table.py`, `host/props/` | The table that the two sit at. `tools/art/make-props.py` makes the pictures |
| `host/window.py` | Keeps all of these on top of other windows, but behind the task bar |
| `host/thing.py` | What a cat pushes off the edge: a small window that falls down the screen |
| `host/listening.py` | Being spoken to: to whom, who is silent meanwhile, and where the words go |
| `host/ears.py` | The microphone and speech to text, a program of its own |
| `host/calling.py`, `host/names.py` | Calling an avatar by his name: whom to wait for, and the program that waits |
| `host/models.py` | The models for that, and fetching them |
| `host/helper.py` | What `avatar.py` and `ears.py` have in common: programs that the host starts and talks to |
| `host/alone.py` | Starting the host so that it goes on by itself, and the log |
| `host/sounds/`, `tools/make-sounds.py` | The noises of the avatars, and the program that makes them |
| `avatars/` | The avatars themselves: [the format](avatars/README.md) |
| `skills/make-avatar/` | A skill for Claude that makes an avatar from a picture or a description: `draw.py` has the pictures drawn, `sheet.py` puts them together, `install.py` checks the result and copies it to the person's own avatars |
| `ai/` | A skill and an MCP server for other AIs, both small clients: [how to use them](ai/README.md) |
| `examples/` | Two small clients, in Python and Node: [the guide](docs/CLIENTS.md) |
| `tools/art/` | How the avatars here were drawn: their descriptions, and tools that bring new drawings into the project |

## From a reply to a voice

```mermaid
sequenceDiagram
    actor P as Person
    participant C as Claude Code
    participant R as register.tsx
    participant H as Claude model
    participant S as host.py
    participant A as avatar.py

    P->>C: message
    C->>R: prompt.submit
    R->>S: stop, then state: working
    S->>S: loads the voice, if it is a human one
    S->>A: working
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
            R->>S: say, with feeling
        end
    end
    S->>S: waits for the session's turn
    S->>A: sentence, letters, mouth movements
    S-->>P: sound
    A-->>P: face, mouth and bubble
    C->>R: classic.Stop
    opt background tasks still run
        R->>S: state: background
        S->>A: background
    end
```

1. A new message stops the voice, and lets the host load it while Claude is thinking.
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
- The host keeps the avatar, voices, speed, show and hiding time, as every client has those. The plugin
  reads its files and asks it to change them with `askHost()`. When something changes elsewhere, in an
  avatar's menu say, the host tells the plugin, which reads them again.
- The rest means something to Claude only, and is in the plugin's store: `change()` writes it.
- `forgetOwn()` empties the session's layer in both places. `moveOut()` hands over what the plugin kept
  itself until version 0.4.

## The host

One process for all sessions. The first relay starts it, `host.lock` keeps it single, and it ends five
minutes after the last client has gone.

```mermaid
classDiagram
    direction LR
    class Host {
        +clients : connection → Client
        +sessions : id → Session
        +connect(hello)
        +receive(client, messages) errors
        +make()
        +play()
        +live() bool
    }
    class WebService {
        +may_enter(headers, port)
        +connect()
        +messages()
    }
    class Client {
        +name : string
        -connection : secret
        +send(event)
    }
    class Session {
        +key, label : string
        +doing : string
        +suggested : settings
        +round : int
        +voice, speed
        +choose(change)
        +reset()
        +tell()
    }
    class Said {
        +id, text, mood, kind
        +begin()
        +end(how)
    }
    class Turns {
        -waiting : session → sentences
        -holder : session
        +add(session, sentence)
        +next(now)
        +drop(session)
    }
    class Maker {
        +make(text, voice, speed) sound
        +warm(voice)
        +rest()
    }
    class Look {
        +voice, bleep
        +character
        +line(occasion)
    }
    class Choices {
        +of(session) settings
        +change(change, session)
        +change_voice(avatar, voice, session)
        +reset(session)
    }
    class Screen {
        +update(session, state)
        +send(message)
        +check(now)
    }
    Host *-- WebService
    Host *-- "*" Client
    Client *-- "*" Session
    Session --> "0..1" Look : wears
    Said --> Session
    Host *-- Turns
    Turns o-- "*" Said : sentence by sentence
    Host *-- Maker
    Host *-- Choices
    Host *-- Screen : avatar.py
```

- **A client** is a program that connects, **a session** one thing it is represented by. Each Claude
  Code session is a client called `Claude Code` with one session, whose key is the session's id.
- `POST /v1/connect` stays open and carries the events; `POST /v1/messages` carries what the client
  says; `POST /v1/say` does all in one. [The guide](docs/CLIENTS.md) lists the messages.
- **Settings.** What the person chose for the session counts first, then what the client suggests in
  `open`, then what is chosen for all. Only the plugin's settings panel may change the last. Its relay
  proves that it is one with a random value from `host.json`.
- **Turns.** Sessions speak in the order they asked. One keeps its turn while it has more to say, and
  for 1.2 seconds after, as the model's next sentence may be on its way.
- One thread makes sound and one plays it, a sentence at a time, so that the first is heard while the
  next is made. `stop` raises the session's `round`, and all its older work is dropped.
- The voice model, about 230 MB of memory, is loaded when a session with a human voice starts to work,
  and let go after five quiet minutes.
- The mumbling voice knows when each letter is said. For a real voice, the mouth and the letters are
  read off the loudness of the sound. Words that are only to be read take the same time, in silence.
- **The relay** remembers how each session was opened and what goes on in it, and tells a new host when
  the old one ended.
## Listening

```mermaid
sequenceDiagram
    actor P as Person
    participant A as avatar.py
    participant H as host.py
    participant E as ears.py
    participant R as register.tsx

    P->>A: click
    A->>H: talk
    H->>H: stops this session, holds the others
    H->>E: listen (starts it when it does not run)
    loop while the microphone is open
        E-->>H: hearing: how loud, words so far
        H-->>A: ear: the same, for the bubble
    end
    E-->>H: heard, after a pause or a second click
    opt When heard on Send
        H->>H: waits half a second for a click
    end
    H-->>R: heard, with isSure
    R->>R: takeIn(): message box, or prompt
```

- `ears.py` is a program of its own because a model takes much memory, all of which comes back when it ends, five
  minutes after it was last used. The microphone opens before the model is loaded, so that no word is lost.
- `Pause` decides when somebody has finished, from what Silero's model says about each 32 milliseconds.
- Moonshine shows words while they are spoken, and works them out once more as a whole at the end. Parakeet only
  does the latter.
- `hold()` stops the sound of other sessions in the middle of a sentence, and lets it go on afterwards.
- **By name**: `names.py` runs as long as somebody can be called, with a model that knows only the names. On a call it
  hands over the sound from before the name, so that no word is lost while the large model loads. `ears.py` turns all of
  it into text and drops everything up to the name; where in the sound that ends cannot be told well enough to cut there.
  When nothing follows, he goes on listening.
- Two `Attention`s listen for names, one without end and one that begins afresh in quiet moments: each misses names that
  the other hears. While an avatar says a name himself, both are deaf.
- `takeIn()` keeps the words when the session has no message box on the screen, and tries again every two seconds.

## The avatar program

One process for all sessions. The host starts it with the first avatar, talks to it through its input and
output, starts it again when it breaks down and ends it when nobody needs it. So no other program can
listen in on what is said. It is in three files: `figure.py` has the rules, without anything on the screen, `head.py` one head, and `avatar.py`
the crowd. What a head says himself, when he is poked say, goes to the host as well, which speaks it
when nobody else is speaking.

```mermaid
classDiagram
    direction LR
    class Crowd {
        +heads : session → Head
        +order : session[]
        +stacked : bool
        +tick()
        +obey(message, now)
        +meet(session, state)
        +arrange()
        +to_front(head)
        +restack(stacked)
        +tell(message)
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
    class Screen {
        <<in the host>>
    }
    Crowd *-- "*" Head : one for each session
    Crowd <--> Screen : JSON lines
    Head o-- "0..1" Thing : pushes off the edge
```

About thirty times a second `tick()` reads what the host has sent and lets every head live. A sentence
names its session, so the right head speaks and comes to the front.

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
    Idle --> [*] : session ends, or its client is gone for 10 seconds
    Away --> [*]
```

- Speaking is not a state of its own: a sentence brings its feeling as a face over any of these, and
  the state shows again after it.
- *Working*, *Background* and *Waiting* keep him awake, for two hours at most, or half an hour for
  *Waiting*, in case the plugin never says that it ended. During long work the plugin says so again
  every minute.
- He leaves by `sink`, `fly`, `stroll` or `bounce`, towards a side with no other screen behind it, and
  sinks when there is none. Coming is the same way backwards.
- A click while Claude is heard stops the voice: the program tells the host. Any other
  click is a poke.

## Files

All are in the speech folder, `~/.claude-speech` unless set otherwise.

| File | Written by | Holds |
|---|---|---|
| `choices/all.json` | host | What was chosen for all sessions |
| `choices/<session>.json` | host | What was chosen for this one; forgotten 90 days after it was last used |
| `choices/hidden.json` | host | Whether all avatars are hidden |
| `avatar-place.json` | avatar | Place, size and options of the stack, and of each head when split |
| `host.json` | host | Its port, its process and the secret with which a newer plugin may replace it; gone when it ends |
| `models/` | host | The models that listen, once one was chosen |
| `host.lock` | host | One host at a time |
| `speech.log` | all | Timings and faults, never what was said; starts over at 200 KB |

The other settings are in the plugin's store, kept by Claude Code. What is being said is never in a file.
Files named `avatar-voices`, `avatar-show`, `avatar-usual`, `avatar-hidden` and `avatar-own-…` are from
version 0.4 and before. The host read them once, and leaves them for who goes back to that version.

## When something fails

Speech is an extra, so nothing here may hurt a reply.

| Fault | What happens |
|---|---|
| The chosen model cannot be reached | Haiku words the answer |
| Haiku cannot be reached either | The answer's own first sentence and closing question are spoken |
| The host ends | The relays start it again and open their sessions once more; sentences that were waiting are lost |
| The relay ends | It is started once more; then a single notice, and silence |
| A session's app crashes | Its avatar leaves after ten seconds |
| The avatar program ends | The host starts it again; the voice goes on |
| The microphone cannot be used, or `ears.py` ends | The avatar says so, and the others go on speaking |
| Port 47800 is taken | The host uses the next free one |
| The plugin is newer than the host | The host makes room for the new one, after the sentence |
| One sentence cannot be spoken | It is logged, and the next one is spoken |
| An `avatar.json` is wrong | It is logged with the reason, and he is not shown |
| Work outlives the plugin, as in a reload | `aside()` logs it |
| A game or film fills the screen | The avatars hide until it ends |
