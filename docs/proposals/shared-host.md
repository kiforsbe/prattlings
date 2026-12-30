# Proposal: a shared host that any program can use

> **Steps 1, 2, 3a, 4 and 5 are built**, the rest is a draft: see [the way there](#the-way-there). What is there now is in
> [the architecture](../../ARCHITECTURE.md) and [the guide for clients](../CLIENTS.md); where they differ, those
> are right. This describes how things look when programs other than Claude can show an avatar
> and speak. Parts marked **new**, **changed**
> or **gone** are compared with version 0.4.0.

- [Why](#why)
- [Overview](#overview)
- [Clients and sessions](#clients-and-sessions)
- [Who does what](#who-does-what)
- [The web service](#the-web-service)
- [The protocol](#the-protocol)
- [Three clients](#three-clients)
- [An avatar for you](#an-avatar-for-you)
- [Other AIs](#other-ais)
- [How you talk to Claude](#how-you-talk-to-claude)
- [Listening](#listening)
- [Inside the host](#inside-the-host)
- [The life of a session](#the-life-of-a-session)
- [Settings](#settings)
- [Other systems](#other-systems)
- [Security](#security)
- [When something fails](#when-something-fails)
- [The way there](#the-way-there)
- [Open questions](#open-questions)

## Why

| Today | With a host |
|---|---|
| Every session loads its own voice model: about 300 MB each with a human voice | One model, 300 MB in all |
| Sessions take turns through a lock file, in no particular order | One queue, first come first served |
| Four private channels: command lines, state files, shared memory and a lock | One protocol, the same for everybody |
| Only a Claude Code session can have an avatar | Any program can open sessions, each with an avatar and settings of its own |
| A client must know folders, file names and voices | A client knows the name of an avatar |
| A crashed session is found by looking for its process | The connection breaks, and the avatar leaves |

## Overview

```mermaid
flowchart TB
    subgraph clients["Clients: what to say, and when"]
        plugin["Claude Code session<br/>«plugin» register.tsx"]
        tool["speak<br/>«command line» <b>new</b>"]
        other["Any other program<br/>in any language <b>new</b>"]
    end
    model["Claude model"]
    connect["«relay» connect.py <b>new</b><br/>one for each session"]
    subgraph shared["Shared: how it sounds and looks"]
        host["«program» host.py <b>new</b><br/>connections, turns, voice"]
        avatar["«program» avatar.py <b>changed</b><br/>draws the characters"]
        files[("~/.claude-speech<br/>choices and avatars")]
    end
    sound(["Sound"])
    desk(["Desktop"])

    plugin <-->|"words it"| model
    plugin <-->|"JSON lines"| connect
    connect <-->|"web service"| host
    tool <-->|"web service"| host
    other <-->|"web service"| host
    host <-->|"JSON lines"| avatar
    host <--> files
    host --> sound
    avatar --> desk
```

The host is the only one that plays sound and the only one that writes the shared choices. The avatar
program stays separate, so that making speech never makes the pictures stutter, and a fault in one
does not take the other along. The host starts it and talks to it directly, through its input and output,
because it is the one program that sees the text of every session.

The relay exists because a Claude Code plugin can start programs but not hold a connection open itself. It
passes lines on, and starts the host when there is none.

## Clients and sessions

A **client** is a program that connects. A **session** is something it wants to be represented by: one
avatar or voice, with its own settings, state and place in the queue. This is the host's own idea of a
session; a Claude Code session is just one thing that can be represented by one.

```mermaid
flowchart LR
    subgraph c1["Client: Claude Code"]
        a1["website"]
        a2["prattlings"]
    end
    subgraph c2["Client: backup tool"]
        b1["nightly"]
    end
    subgraph c3["Client: agent runner"]
        d1["researcher"]
        d2["writer"]
    end
    subgraph host["Sessions in the host"]
        h1["Quill, Hoot-talk<br/>working"]
        h2["Baron Soot, human voice<br/>asleep"]
        h3["Sprocket, bubbles only<br/>idle"]
        h4["Biscuit<br/>waiting"]
        h5["only a voice, no avatar<br/>speaking"]
    end
    a1 --> h1
    a2 --> h2
    b1 --> h3
    d1 --> h4
    d2 --> h5
```

- **One client, many sessions.** A program that runs several agents can give each its own avatar over
  one connection. Most clients have one session.
- **One name, several connections.** Every Claude Code session runs its own plugin, so each connects by
  itself, all as `Claude Code`. To the host they are one client with several sessions.
- **A session has a key**, chosen by the client: a Claude Code session's id, or simply `nightly`. Client
  and key together name the session, so two programs can both have a `main`.
- **A session is remembered.** What the person chose for it is found again when the same key is opened
  another time. So the backup tool is Sprocket every night, once you made it so.
- **A session outlives a short break.** When the connection breaks, it waits ten seconds for its client
  to come back before the avatar leaves.

| Belongs to | What |
|---|---|
| Client | Name, connection, whether it is muted |
| Session, while it is open | Label, what is going on (`doing`), sentences waiting to be spoken |
| Session, remembered | Avatar, voice, speed, show, hides, place when the stack is split |
| All sessions | The global settings, and the stack |

## Who does what

| Task | Today | Proposed |
|---|---|---|
| Is this worth saying? How to word it? | plugin | the client |
| Is the person looking? (When, In view) | plugin | the client |
| Thoughts, notes, models, costs | plugin | plugin only |
| Text to sound, mouth movements | each session's `speaker.py` | **host** |
| Whose turn it is | `speaking.lock` | **host** |
| Which voice an avatar has | files, read by three programs | **host** |
| An avatar's own lines: hello, good night | plugin and `avatar.py` | **host** |
| Drawing, stacking, dragging, pokes, menu | `avatar.py` | `avatar.py` |

| Part | Change |
|---|---|
| `host/host.py` | **new**: accepts connections and ties the rest together |
| `host/turns.py` | **new**: the queue |
| `host/speech.py` | **changed**: today's `speaker.py`, with one queue instead of one process for each session |
| `host/ears.py`, `listening.py`, `models.py` | **new**: the microphone, and speech to text with Moonshine or Parakeet |
| `host/avatars.py` | **changed**: finds avatars and picks their lines, now in the plugin and in `avatar.py` |
| `host/web.py` | **new**: the web service, and who may use it |
| `claude/connect.py`, `host/speak.py` | **new**: the relay and the command line |
| `bleep.py`, `voices.py`, `thing.py`, `avatars/` | as they are, but in `host/` |
| `window.py` | as it is, but in `claude/` |
| `stage.py`, `speaking.lock`, `avatar-now-*.json` | **gone**: the host tells `avatar.py` directly |

## The web service

Every client reaches the host the same way: through a small web service on this computer, at
`http://127.0.0.1:47800/v1/`. Nearly every language can use it as it is, it can be tried with `curl`,
and it is not tied to Windows. There is no key to copy and nothing to set up.

| Request | Does |
|---|---|
| `POST /v1/say` | Everything in one: opens the session, speaks, and closes it after the last word |
| `POST /v1/connect` | Takes a `hello`. The answer stays open and carries the host's events, one JSON object to a line. While it is open, the client is connected |
| `POST /v1/messages` | One message of the protocol, or a list of them |
| `GET /v1/avatars` | The installed avatars, with their characters |

```powershell
curl.exe http://127.0.0.1:47800/v1/say --json '{"client": "backup tool", "session": "nightly", "avatar": "robot", "text": "The backup is done."}'
```

A program that only announces things needs `say` and nothing else. One that wants to be present, show
what it is doing and hear about clicks uses `connect` first. The first event is `welcome`, with a long
random `connection`. The client sends it along with its `messages`, as `Authorization: Bearer …`. Only
that connection can control the sessions it opened, and only it hears about them.

Everything that does something is a `POST` with JSON, never a `GET`. [Security](#security) says why.

### Finding the host

The port is 47800. If that is taken, the host uses the next free one. It writes the one it got to
`~/.claude-speech/host.json` and removes the file when it ends:

```json
{"protocol": 1, "port": 47800, "pid": 12345, "panel": "…"}
```

`panel` is for the settings panel only: see [Security](#security). The relay and `speak` read this file
and start the host when there is none. A simple script can use the usual port and leave the file alone.

## The protocol

JSON objects in UTF-8, both ways. A client connects once, says who it is, and opens as many sessions as
it needs.

### From the client

| Message | Fields | Meaning |
|---|---|---|
| `hello` | `protocol`, `client` | Always first, in `connect`: who is connecting |
| `open` | `session`, `label`, `avatar`, `voice`, `show`, `listens`, … | Opens a session under this key. With `listens`, a click on the avatar starts [listening](#listening). The settings are suggestions: what the person chose for this session goes before them |
| `state` | `session`, `doing` | `idle`, `working`, `background`, `waiting` or `failed` |
| `say` | `session`, `id`, `text`, `mood`, `kind` | Joins the queue. `kind` is `speech` or `thought` |
| `remark` | `session`, `occasion` | One of the avatar's own lines: `hello`, `start`, `permission`, `goodnight` |
| `stop` | `session` | Drops everything this session has said or is saying |
| `choose` | `session`, `scope`, and any of `avatar`, `voice`, `show`, `speed`, `hideAfter` | The person changed a setting in the client, for this session or for all. For all: the settings panel only |
| `reset` | `session` | The session follows the global settings again |
| `close` | `session` | The avatar says good night and goes. What was chosen is kept |
| `allow`, `mute` | `site` or `client`, `on` | Lets a website in, or silences a program. The settings panel only |

### From the host

| Event | Fields | Meaning |
|---|---|---|
| `welcome` | `protocol`, `connection`, `avatars` | The client is known; these avatars are installed |
| `opened` | `session`, `avatar`, `character`, `settings` | The session is there. `character` holds the avatar's `manner` and `examples`, for clients that word things with a model of their own |
| `speaking` | `session`, `id` | This sentence begins |
| `done` | `session`, `id`, `how` | `spoken`, `read` (bubble only), `stopped` or `failed` |
| `clicked` | `session` | The person clicked the avatar to stop him |
| `heard` | `session`, `text` | What the person said to this avatar. Only for sessions opened with `listens` |
| `settings` | `session`, what changed, `character` | Something was changed in his menu or for all sessions. With another avatar comes another character |
| `blocked` | `site` | A website was refused. The settings panel only |

A client with a single session may leave `session` out everywhere after `open`. A whole conversation
can be this short, the first in `connect` and the rest in `messages`:

```json
{"cmd": "hello", "protocol": 1, "client": "backup tool"}
{"cmd": "open", "session": "nightly", "label": "Nightly backup", "avatar": "robot"}
{"cmd": "say", "id": 1, "text": "The backup is done.", "mood": "proud"}
{"cmd": "close"}
```

What is refused is in the answer to `messages`: `{"errors": [{"code", "message", "session"}]}`, empty when
all went well. Unknown fields are ignored and unknown messages refused, so that both sides can grow. A
new `protocol` number is only for changes that break this.

### How it maps to today

| Today | Proposed |
|---|---|
| Start `speaker.py`; write `avatar-now-<session>.json` | `hello`, then `open` with the Code session's id as key |
| Write that file again | `state` |
| `say` with voice, bleep numbers and the avatar's folder | `say` with text and mood; the host knows the rest |
| `warm` | not needed: `state: working` tells the host that speech is likely |
| `log` | stays in the client |
| `avatar-own-<session>.json`, and the plugin's store | The host's memory of the session |
| Session gone when its process is | Session gone when the connection breaks, or on `close` |
| `Stage.show()`, `Stage.click()` | host and `avatar.py`: `show` and `click`, between those two only |

## Three clients

### A script, with no model at all

```powershell
speak --session nightly --avatar robot --mood proud "The backup is done."
```

The command connects, opens the session, speaks and closes it. The next night `nightly` looks and
sounds as you left it.

### A program with a model of its own

```mermaid
sequenceDiagram
    participant P as Program
    participant L as Its own model
    participant H as host.py
    participant A as avatar.py

    P->>H: hello (client: build watcher)
    H-->>P: welcome
    P->>H: open (session: main, avatar: owl)
    H->>H: remembered choices, then suggestions, then global
    H->>A: Quill appears
    H-->>P: opened, with Quill's character
    P->>H: state: working
    H->>A: working
    P->>L: result + Quill's character
    L-->>P: "One gathers the build has passed."
    P->>H: say (id 1, mood: proud)
    H->>H: waits for its turn
    H->>A: show: sentence, letters, mouth
    H-->>P: speaking (id 1)
    H-->>P: done (id 1, spoken)
    P->>H: close
    H->>A: good night, and off he goes
```

### Claude

The plugin keeps everything that makes it more than a loudspeaker: the first line at once, notes and
thoughts, When, the choice of models and the settings panel. Only its last step changes, from its own
speech program to the relay. Each Code session is one client session, with the Code session's id as its
key, so it keeps its avatar when you come back to it.

```mermaid
sequenceDiagram
    participant C as Claude Code
    participant R as register.tsx
    participant M as Claude model
    participant H as host.py

    C->>R: prompt.submit
    R->>H: stop, state: working
    C->>R: turn.step
    R->>R: note or answer? in view?
    R->>M: answer + character from opened
    M-->>R: [feeling] sentence, one by one
    R->>H: say, for each sentence
    C->>R: classic.Stop
    R->>H: state: idle or background
```

## An avatar for you

**Built: the skill that makes avatars, and your avatar for what you say. Typing and choices are still ideas.** As in a classic role-playing game, two characters face each other: you on the left, and whoever
you talk to on the right. Your avatar is where your words come from, spoken or typed.

```
   ┌──────────────────────────────┐        ┌───────────────────────────────┐
   │ Make the header smaller._    │        │ As you wish. It was enormous. │
   └──┐                           ┘        └                           ┌───┘
     (you)                                                       (Baron Soot)
```

### Facing each other

They always look at each other, without a setting for it. Where the one you talk to sits decides it: on the right side of the
screen he looks to the left, and you sit on the left and look to the right. Drag him to the other side, and both change over.

**Sits** says how far apart you are:

| | |
|---|---|
| **Across the screen** | As far from your edge as he is from his. No table; now and then one of you pulls up a megaphone |
| **At a conference table** | Closer, with a laptop, papers and coffee |
| **At a dinner table** | As close, with stew, bread and a candle between you |
| **At a podcast desk** | Side by side, a microphone before each of you |
| **Next to each other** | As close as at the podcast desk, with nothing in front of you |

- **As drawn means looking to the right.** An avatar that looks straight ahead does not seem to face anybody, mirrored or not. So
  `make-avatar` can draw a character at a slight angle, the way Baron Soot sits: turned to the right, with the whole face still visible, with `"facing": "right"`.
- An avatar that was drawn looking to the left says so with `"facing": "left"` in his `avatar.json`, and the rule is applied to
  where he looks, not to whether he is mirrored.

### What yours does

| | |
|---|---|
| **Click him** | His bubble opens as a box to type in. Enter sends, Escape closes |
| **Click him again, or hold him** | You speak instead, and see your words in his bubble |
| **You type in Claude's own message box** | Your avatar shows it too, shortened, so that the talk on the desktop is whole |
| **Claude asks you something with choices** | They appear in your bubble as a list, as in the games. Click one |
| **Claude waits for you** | He looks up and taps his foot |
| **Claude works** | He leans back |

### Where your words appear

You start as today: click the avatar you want to talk to, or call his name. What changes is only who shows it:

| | With an avatar of your own | Without |
|---|---|---|
| Baron Soot starts to speak | Yours stays away, unless **Comes up** is set to **When somebody speaks** or **Always**. The first proved to be a bother | |
| You click Baron Soot, or call him | He listens, and yours comes up to face him | He listens |
| The moving line, and your words while you speak | In **your** bubble | In his bubble |
| The half second to think again, before it is sent | In your bubble. A click on either of you stops it | In his |
| He understood nothing | He says so, as it is he who did not hear | The same |
| His answer | In his bubble | In his bubble |

So the words of each are always beside the one who says them. Who has made an avatar of their own sees it without
further ado; **You** in the panel chooses another, or none. Without one, everything is as it was.

### Whom he talks to

There is one of you, however many sessions there are. He turns to the one he talks to:

1. whom you named: "Hey Biscuit, …", also when typed
2. else the avatar you clicked last, or who spoke to you last

The one he faces stands in front, opposite him. The others stand behind that one, as in the stack today. His bubble always
says to whom it goes, so that nothing lands in the wrong session.

### How it would work with Claude

- **What you type** takes the way of what you say: `heard` to the plugin, which gives it to Claude as your own words.
- **What you type elsewhere** comes to the host from the plugin, when a message is sent: a new message `person`, with the
  text, that is only shown.
- **Choices** come from the question that Claude asks. Whether a plugin may answer it in place of the dialog has to be
  tried. If not, a click on a choice can only bring the session to the front.
- **Permissions stay in the app.** A bubble on the desktop is too easily clicked by mistake for "yes, delete that".
- **What does not work from there**: pictures, files named with `@`, and commands with a slash. For those, use the app.

### What is new to build

- A second place on the screen, and heads that turn [to each other](#facing-each-other). Mirroring exists already.
- A box to type in. Avatars never take the keyboard today, and this one may only do so after a click.
- `avatar.json` needs nothing new: any avatar can be you. Nicer is one of your own: see below.

### Making one from a picture

**Built**: `skills/make-avatar`. You give Claude a picture and say "make this my avatar". It works for any avatar, not only for
yours, and also from a description alone.

```mermaid
flowchart LR
    picture["Your picture,<br/>or a description"] --> look["Claude looks at it, and<br/>asks about style and character"]
    look --> first["One portrait, or one in<br/>each of a few styles"]
    first --> shown["Preview: cut out,<br/>as large as on the desktop"]
    shown -->|"you say yes"| faces["Twelve faces, a blink and<br/>an open mouth, as edits of it"]
    shown -->|"not yet"| look
    faces --> sheet["Sheet, cut to size,<br/>solid edges"]
    sheet --> json["avatar.json: name, voice,<br/>lines, manner, nicknames"]
    json --> check["Checked, and shown<br/>on the desktop"]
```

- **Nothing is set by hand.** The mouth is where the picture with the open mouth differs from the first one, and pictures that came
  out shifted are moved back. The four avatars that come with the plugin needed their places measured.
- **You see a preview first**, and nothing else is drawn before your yes, as the other pictures take a while and cost image credits.
- **Eight styles** to choose from, or your own words for another: ink, pixel art, clay, comic, flat, anime, crayon and plush.
- **It is a drawing, not a copy.** A photo becomes a character in the style you chose. The
  same hair, glasses and beard, recognizable and friendly.
- **The picture leaves your computer.** The drawing is done by an online image model, so the skill asks before it sends a
  photo. For a photo of somebody else, ask them first.
- **It lands in `~/.claude-speech/avatars`**, so it stays out of the project, survives updates and is in the menu after the
  next message.
- **Your own avatar needs less**: he has no lines of his own for greeting or for permission, and no voice, as you have one.

### Small steps

1. The skill `make-avatar`, which is of use at once: **built**
2. Your avatar, facing the one you talk to, with what you say in his bubble: **built**. Typing into it is not
3. Showing what you type in the app
4. Choices as a list

## Other AIs

**Built.** An AI that is not Claude Code can speak too. There are two ways, both in [`ai/`](../../ai/README.md), and
both end in one `POST /v1/say`.

```mermaid
flowchart LR
    can["An AI that can run commands"] -->|"reads"| skill["«skill» speak-aloud"]
    skill -->|"speak.py"| host["host.py"]
    cannot["Any AI program<br/>with MCP"] <-->|"tool: say"| mcp["«MCP server» mcp_server.py"]
    mcp --> host
```

| | Skill | MCP server |
|---|---|---|
| For | AIs with a command line, such as coding agents | Programs that support MCP but run no commands |
| What it is | A text that says when and how to speak, with a small script | A program with one tool, `say` |
| Set up | Copy a folder | A few lines in the program's settings |
| Who decides to speak | The AI, each time | The AI, each time |

Compared with the plugin both are simple: the AI has to think of speaking, and spends a few words on it. Nothing
shows that it is at work. That is why Claude Code should use neither: its plugin does more, and everything would be said
twice.

Later the MCP server could stay connected and offer more, such as a state for the avatar, or
[listening](#listening): a tool that asks the person something and returns what they say.

## How you talk to Claude

You look at a web page. Behind it, Claude works on your website, and Baron Soot sits in the corner for that session.

| | You | What you see and hear |
|---|---|---|
| 1 | Click Baron Soot | He stops talking, as do all others. He pricks up his ears, and an empty bubble with a small moving line shows that he hears you |
| 2 | "Make the header a bit smaller, and use the darker blue." | The words appear in the bubble while you speak. With Parakeet they come when you have finished |
| 3 | Stop talking | After a second and a half he takes it as finished. The bubble shows the whole sentence |
| 4 | | The words are in the message box of the website session |
| 5 | Look at them, change what is wrong, press Enter | Claude starts, and Baron Soot goes to work |

You did not have to find the right window first: the avatar is the session. With several sessions, click the one you
want to talk to.

### If you do not want to press Enter

Set **When heard** to **Send**. Then step 5 falls away: he repeats what he heard in his bubble for half a second, and
sends it. A click in that time stops it, and the words go to the message box instead, so that a misheard sentence need
not reach Claude. That way you never leave what you are doing: click, speak, and hear the answer.

### When it goes otherwise

| What happens | What he does |
|---|---|
| You think for a moment in the middle | A second and a half is allowed. For longer, just click him again afterwards: the new words are added to the first |
| You changed your mind | End with "ignore that", "never mind", "scratch that", "forget it" or "cancel that", or right-click him while he listens: it is forgotten |
| He was talking | He stops, and listens. What he still had to say is dropped, but it is written in the session |
| Claude is still working | The words wait in the message box. With **Send**, they go to Claude as if you had typed them meanwhile |
| Claude waits for your permission, or for an answer to a question with choices | You answer that on the screen. Words cannot press those buttons, and guessing at a yes would be dangerous. What you said is kept until the question is gone |
| The session is not open on the screen | He keeps the words, says so in his bubble, and puts them in when you open it. With **Send** they go at once |
| He understood nothing | He says so, in his own way |
| No avatar, only a voice | There is nobody to click, so there is no listening. The button row could get a **Talk** button for that |

### Talking to other programs

The same works for every client that stays connected. It opens its session with `"listens": true`, and what you say to
its avatar comes as an event:

```json
{"ev": "heard", "session": "tea", "text": "Five more minutes, please."}
```

| Client | Can you talk to it? |
|---|---|
| Claude | Yes, into the message box |
| Your own program | Yes, with `listens`. What it makes of the words is up to the program |
| An AI through the MCP server | With a second tool, `ask`: it says a question aloud, waits for your click and returns your answer |
| An AI with the skill, or a script that uses `/v1/say` | Not at first, as it is gone when it has spoken. It could wait for an answer the way `ask` does |
| A website, even an allowed one | No |

The rules are the same for all: only your click opens the microphone, and the words go to that one session. The avatar's
menu names the program he belongs to, so you know whom you talk to.

### Several AIs at once

You say whom you mean, and the host brings the words to the client that this avatar belongs to: "Hey Baron, …" to a Claude session,
"Hey Sprocket, …" to another AI. This works for every client that can take a message:

| When you speak, the AI is | How the words reach it |
|---|---|
| Claude, busy or idle | Its plugin gives them to the session. **Built** |
| Another AI, waiting for your answer | It asked with `ask`, and gets your words as the answer. Not built |
| Another AI, busy with something else | The host keeps them, and it gets them the next time it speaks or asks. Not built |
| Another AI, idle | A skill cannot wake it. That takes a small relay for that AI, which stays connected and starts it again with your words, as the plugin does for Claude. Not built, and only possible where the AI can be continued from outside |

An avatar who cannot be spoken to does not come when he is called, so words are never lost without a sign. Each AI should have
an avatar of its own: with the same one twice, a click tells them apart, a name does not.

### Calling him by name

As a choice, off unless you switch it on: say "Baron Soot", and he listens as if you had clicked him. The name also
chooses the session, so "Biscuit" reaches the other one.

```mermaid
flowchart LR
    mic(["Microphone"]) --> name["A tiny model<br/>waits for the names"]
    name -->|"Baron Soot!"| host["host.py<br/>as if he was clicked"]
    host -->|"starts"| ears["ears.py<br/>understands what you say"]
    ears --> session["His session"]
```

- **Two models.** The one that waits knows only names: a few megabytes, and little work for the processor. The large one
  is loaded when he is called, and leaves after five quiet minutes, as with a click.
- **The microphone is open all the time**, and Windows shows it. What it hears goes through the tiny model on this
  computer and is forgotten at once.
- **It pauses while an avatar speaks**, or he would call himself.
- **It listens only for avatars that are there** and belong to a session you can talk to. Two sessions with the same
  avatar: the one that was in front last.
- **The large model has the last word.** The tiny one only suspects that a name was said. The large one has to find it in what it
  understood, at the beginning of a sentence or after a "Hey". Until then nobody looks up, and whoever speaks goes on. Of 134
  real calls that the tiny model noticed, 130 passed; of its false alarms, none.
- **It will be wrong now and then.** Names of two words are safer than short ones. An avatar can bring nicknames in his
  `avatar.json`. When he wakes for nothing, he goes quiet again after eight seconds, and nothing is sent.

Measured with Kokoro's voices, noise added, and chatter before each name:

| | Heard |
|---|---|
| "Hey" and the name | 36 of 40 |
| The name and a request in one breath | 31 of 40 |
| The name alone | 29 of 40 |
| For nothing, in about six minutes of talk with words that sound alike | 3 times, always "Quill", for "quilt" and "quieter" |

It takes 2 to 4 % of one processor core and 80 MB of memory.

### What it is not

- **He does not listen by himself**, unless you switch on [his name](#calling-him-by-name). Without that, no microphone
  is open between clicks.
- **It is not a conversation where you both just talk.** You click for each thing you say. Letting him listen again by
  himself after an answer would be possible later, as a choice.
- **It does not control the app.** Everything you say is text for Claude, also "stop" or "yes".

## Listening

This part is about how that is built.

The host does the listening, so the microphone and the model are there once, whatever the client.

```mermaid
sequenceDiagram
    actor You
    participant A as avatar.py
    participant H as host.py
    participant R as register.tsx
    participant B as Message box

    You->>A: click
    A->>H: click
    H->>H: all avatars fall silent
    H->>A: listening
    You->>H: speech, through the microphone
    H->>H: a pause, or another click
    H->>A: what he heard, in his bubble
    H-->>R: heard, for this session only
    R->>B: added after what is there
    alt The box is not open
        R->>R: keeps it until the session is
    else You chose to send at once
        R->>R: sends it as a prompt
    end
```

### What a click does

| Click | Avatar of a session that listens | Any other avatar |
|---|---|---|
| While he talks | Stops him, and starts listening | Stops him |
| While he listens | Finishes | |
| Otherwise | Starts listening | Teases him, as today |
| **Shift** and click | Teases him | Teases him |

He also finishes after a second and a half of silence, gives up when nothing is said for eight seconds,
and never listens for more than two minutes. A right-click throws away what was said.

### Two models

| | Moonshine Small | Parakeet v3 |
|---|---|---|
| Languages | English | 25 European ones, Swedish among them |
| Size | 123 million parameters | About 660 MB to download |
| Errors in 100 words, by its makers | 7.8 | 15 in Swedish; about 7 in English on a public list |
| Text appears | While you talk | When you have finished |
| Runs with | `moonshine-voice`, 17 MB | `onnx-asr`, on the libraries the voice uses already |
| License | MIT | CC-BY-4.0: NVIDIA must be named in the notices |

Both sit behind one `Listener`, so the rest of the host does not know which one is at work. **Listens
with** in the settings panel chooses between them, for all sessions; none is chosen at first, and then a click teases as before. A model is
downloaded the first time it is chosen, after the panel has said how large it is. It is loaded at the
first click, and let go after five quiet minutes like the voice.

Measured on a Ryzen 7 9800X3D, with ten sentences one could say to Claude, spoken by Kokoro with noise added, and twelve
Swedish ones read by people, from the FLEURS collection:

| | Moonshine Small | Parakeet v3 |
|---|---|---|
| English, 111 words | none wrong | 1 wrong |
| Swedish, 205 words | | 55 wrong, 27 % |
| Time for 5 seconds of speech | 0.19 s | 0.12 s |
| Memory | 330 MB | 1500 MB |

Synthetic voices are easier than people, so English will be less perfect than this. For Swedish, KB-Whisper of
Sweden's National Library should do much better, and could become a third choice.

### Into the message box

Every session runs its own plugin, and a plugin can only write in its own session's box. So the text
cannot end up in the wrong one. What is there already stays, and the new text is added after it.

| The app answers | What the plugin does |
|---|---|
| Filled | Nothing more. You read it, correct it and press Enter |
| No box, or a question is in the way | Keeps the text and tries again when the session is opened or the question is gone. Until then the bubble says that it is waiting |
| No answer | The text may have landed all the same, so it looks in the box before it tries again |

**When heard** in the settings panel is **Fill in** by default. **Send** skips the box, for talking to
Claude without changing windows; mistakes are then sent as well. What the app answers for a session in
the background has not been tried yet.

## Inside the host

```mermaid
classDiagram
    direction LR
    class Host {
        +clients : Client[]
        +accept()
        +retire()
    }
    class WebService {
        -port : int
        -allowedSites : string[]
        +may_enter(request) bool
    }
    class Client {
        +name : string
        -connection : string
        +isPanel : bool
        +isMuted : bool
        +receive(message)
        +send(event)
    }
    class Session {
        +key : string
        +label : string
        +doing : string
        +say(text, mood, kind)
        +stop()
        +close()
    }
    class Settings {
        +avatar, voice : string
        +speed, hideAfter : number
        +show : string
    }
    class Memory {
        +all : Settings
        +of(client, key) Settings
        +choose(session, scope, change)
        +reset(session)
    }
    class Turns {
        -waiting : Session[]
        -holder : Session
        +add(session, sentence)
        +next() Sentence
        +drop(session)
    }
    class Speech {
        +make(sentence) Sound
        +play(sound)
    }
    class Listener {
        <<interface>>
        +hear(sound) string
    }
    class Moonshine
    class Parakeet
    class Avatars {
        +find(name) Avatar
        +line(avatar, occasion) Line
    }
    class Screen {
        +show(session, sentence)
        +on_click(session)
    }
    Host *-- WebService : lets clients in
    Host *-- "*" Client
    Client *-- "*" Session
    Session --> Settings : what counts
    Memory *-- "*" Settings : one for all, one for each session
    Host *-- Memory
    Host *-- Turns
    Host *-- Speech
    Host *-- Listener
    Listener <|.. Moonshine
    Listener <|.. Parakeet
    Host *-- Avatars
    Host *-- Screen : avatar.py
    Turns --> "*" Session : whose turn
```

- **Turns.** Sessions speak in the order they asked, whichever client they belong to. A session keeps
  its turn for a moment between sentences, as today, so that an answer is not cut in two.
- **Speech.** One sentence is played while the next one is made. The voice model is loaded when a
  human voice is first needed, and let go after five quiet minutes.
- **Lifetime.** The first client starts the host. It ends five minutes after the last one has gone.

## The life of a session

```mermaid
stateDiagram-v2
    [*] --> Open : open
    state Open {
        [*] --> Quiet
        Quiet --> Queued : say
        Queued --> Speaking : its turn
        Speaking --> Queued : more to say
        Speaking --> Quiet : done, clicked or stop
        Queued --> Quiet : stop
    }
    Open --> Missing : the connection breaks
    Missing --> Open : opened again within 10 seconds
    Missing --> Remembered : too late, the avatar leaves
    Open --> Remembered : close, he says good night
    Remembered --> Open : open with the same key
    Remembered --> [*] : not opened for 90 days
```

What the avatar shows while the session is open, from working to asleep, stays as it is today. A
session whose avatar has wandered off is still open: he comes back when something happens.

## Settings

For each setting, the first of these that has one counts:

1. what the person chose for this session, in the client or in the avatar's menu
2. what the client suggested in `open`
3. what the person chose for all sessions

So a program can come with a fitting avatar, but never takes a choice away from you.

| Setting | Kept by |
|---|---|
| Avatar, voice, speed, show, hides | host: for all, and for each session |
| Listens with | host: for all |
| Replies, Thoughts, When, When heard, models | plugin: they mean nothing to other programs |

The plugin's settings panel looks the same. It sends `choose` and `reset` instead of writing files,
and hears `settings` when something changes in an avatar's menu. Programs without a panel need none:
the right-click menu has everything that belongs to a session.

## Other systems

The parts are meant to run on more than Windows, although today they do not.

| Part | Mac and Linux |
|---|---|
| Web service, queue, sessions, choices, speech, the plugin, `ai/`, examples | Nothing in them needs Windows, apart from small spots such as the lock file and the path to Python |
| Starting the host by itself, one host at a time, a port for itself alone | A few lines each, in `alone.py`, `host.py` and `web.py` |
| `scripts/setup.ps1` | A script for each system, or one in Python |
| `claude/window.py`: is Claude in view? | Another way on each system. Without it, Claude counts as in view, so it says more, not less |
| `avatar.py`, `head.py`, `figure.py`, `thing.py` | The real work: see-through windows that let clicks pass, the edges of screens, and playing noises. On Linux it also depends on the desktop |

So a first step would be **voices without avatars** on the other systems, which needs only the first three rows. The
avatars could follow in a program of their own for each system: `screen.py` starts it and speaks JSON lines with it, and
does not care what it is made of. It has to be tried on such a machine; none was at hand for this.

New parts should not add to the list: scripts for others to use are in Python, not PowerShell.

## Security

The host can speak a text and show an avatar. The worst a stranger could do is make one say something
silly, or cover a corner of the desktop. The rules are meant for that: programs just work, and what
has no business here is kept out without asking you anything.

| Who | What happens |
|---|---|
| Programs and scripts on this computer | They just work |
| Websites | Refused, without a question. The settings panel lists the last ten, and you can allow one |
| Other computers | They cannot connect: the host listens on `127.0.0.1` only |
| A program that bothers you | **Mute this session** or **Mute this program**, in the avatar's menu |

### Websites

The browser runs on this computer, so a page you visit can make it send requests to the host. Three
checks stop that:

1. **Where it comes from.** A browser adds the site to such a request, as `Origin`. The host refuses any
   request with one, `null` included, unless you allowed that site. It also refuses what the browser
   marks as coming from another site in `Sec-Fetch-Site`.
2. **What it asks for.** Browsers leave `Origin` out of some `GET` requests, such as for pictures. That
   is why a `GET` never does anything here, and a `POST` must say it is `application/json`.
3. **Which address it uses.** A site can make its own name point to this computer. The host answers only
   to `127.0.0.1` and `localhost`, with its own port.

An allowed site is shown by its address, whatever it calls itself, and can do no more than any other
client. The browser may still ask for permission of its own, or refuse.

### Clients among themselves

- **Each has its own sessions.** The random `connection` keeps others from controlling them or hearing
  their events. A session that is connected cannot be opened by another connection.
- **The text goes to one place.** Only `avatar.py` is sent what is said, and the host starts it itself.
- **Settings for all are for the settings panel.** So are `allow` and `mute`. The relay proves that it
  speaks for the panel with `panel` from `host.json`, a random value made at each start. You never see
  it.
- **There are limits**: 8 open sessions to a connection and 64 in all, 200 waiting sentences to a session,
  30 `say` a minute to a client that only uses `/v1/say`, 20 000 letters to a text and 64 KB to a request.
- **Text is only spoken and shown.** The host has no model, opens no file a client names and runs
  nothing it is sent.
- **Nothing secret is logged**: neither `connection` nor `panel` is written to `speech.log`.

### The microphone

- **Only your click opens it.** There is no message that starts listening, so no program can do it
  through the host.
- **You can see it.** The avatar shows that he listens for as long as it is open, and Windows shows its
  own microphone sign.
- **The sound stays here.** It is turned into text on this computer, kept in memory only, and gone
  afterwards. The text is not written to `speech.log`.
- **The text goes to one session**, the one whose avatar you clicked. A website cannot open a session
  that listens, even when it is allowed.

### What this does not stop

- **Any program on this computer can make an avatar speak**, and can give a false name. It could play
  sounds and open windows anyway. With a false name it can find out which look and voice you gave that
  program's session, nothing more.
- **A program under your own account can read `host.json`**, and so change the settings for all. It
  could change the files themselves too.
- **On a shared computer, somebody else who is logged in can reach the host** as well. If the port is
  free, they could even run something there that poses as the host. If that ever matters, a required key
  can be added without changing the messages.

## When something fails

| Fault | What happens |
|---|---|
| The host ends | Relays start it again and open their sessions once more; sentences that were waiting are lost |
| `avatar.py` ends | The host starts it again; the voice goes on |
| A client crashes | Its sessions wait ten seconds, then their sentences are dropped and their avatars leave |
| A client opens a key that is still connected | It is refused. After a reload the old connection breaks at once, so the relay tries again for a few seconds and gets it |
| The plugin is newer than the host | The relay proves itself with `panel`, and the host retires after the sentence |
| The port is taken | The host uses the next free one and writes it to `host.json` |
| There is no microphone, or Windows does not allow it | The avatar says so, and which Windows setting it is |
| Nothing was understood | He says so in his own way, and nothing is filled in |
| The session ends with text still waiting | The text is lost, as an unsent draft would be; it was shown in the bubble |
| `host.json` is left over from a host that crashed | Its `pid` is gone or nobody answers; the client starts the host again |
| Two hosts start at once | A lock file lets one through; the other leaves. The port cannot decide this, since the second would just take the next one. The host also asks Windows for the port for itself alone, which Python's web server does not do by default |

## The way there

| Step | What | What you notice |
|---|---|---|
| 1, **built** | `host.py` with clients and sessions, the web service with all its checks, `turns.py` and the relay; the plugin speaks through them. `avatar.py` keeps reading `Stage` and the state files, which the host now writes | Less memory, orderly turns |
| 2, **built** | The host talks to `avatar.py` directly; `stage.py`, `speaker.py` and the state files go. It keeps the settings that all clients have. `POST /v1/say`, a guide and examples in Python and Node came along | Your scripts can speak |
| 3a, **built** | [For other AIs](#other-ais): a skill and an MCP server | Other AIs can speak |
| 3b | Muting programs, and allowing websites; until then every website is refused | You have a say in who speaks |
| 4, **built** | Listening: measure both models, then `ears.py`, the click, `heard`, and the two settings | You can talk to Claude through his avatar |
| 5, **built** | Calling an avatar by his name | You can talk to Claude without touching anything |
| 6 | [An avatar for you](#an-avatar-for-you), in four small steps. The first is built: a skill that makes avatars from pictures | You and Claude face each other, as in a game |

The command line `speak` was dropped: one `curl` does the same.

Each step can be released and undone by itself. The tests for today's behavior stay, and a set of
recorded conversations tests the protocol from both sides.

## Open questions

1. **Can something urgent go first?** The draft says no: first come, first served. A client could mark
   a sentence as urgent, but then everything is urgent before long.
2. **May a client bring its own avatar?** The draft only allows avatars that are installed, so nobody
   shows pictures you did not choose.
3. **Should new programs be allowed at once, or ask first?** The draft allows them and lets you mute.
4. **How many avatars are too many?** Many open sessions could fill the desktop. The draft counts on
   idle ones leaving; a client could also open a session with only a voice.
5. ~~Is this still "Spoken replies"?~~ No: other programs can use the host as well, so it is now called Prattlings.
6. **Is a click right for listening?** It takes the place of teasing for Claude's avatars. The draft moves
   that to Shift and click; it could also be the other way around.
7. **Should he listen again by himself after an answer?** That would make it a real conversation, but he could take up
   what you say to somebody else. The draft says no: one click for each thing you say.
