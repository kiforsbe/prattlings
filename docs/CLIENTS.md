# Writing your own client

Any program on your computer can have an avatar that speaks. It sends a small web request to the host,
the program that also speaks for Claude. No library is needed, and there is no key to set up.

- [The shortest way](#the-shortest-way)
- [Staying connected](#staying-connected)
- [Messages](#messages)
- [Events](#events)
- [Being spoken to](#being-spoken-to)
- [Settings, and who decides](#settings-and-who-decides)
- [Speaking in character](#speaking-in-character)
- [Good manners](#good-manners)
- [When it does not work](#when-it-does-not-work)

## The shortest way

One request says something and returns when it has been said:

```powershell
curl.exe http://127.0.0.1:47800/v1/say --json '{"client": "backup tool", "avatar": "robot", "text": "The backup is done.", "mood": "proud"}'
```

Or from PowerShell itself:

```powershell
$words = @{ client = 'backup tool'; avatar = 'robot'; text = 'The backup is done.'; mood = 'proud' } | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:47800/v1/say -Method Post -ContentType application/json -Body $words
```

The answer is `{"how": "spoken"}`, or one of the other [ways it can end](#events). The avatar stays for ten
seconds, so that several requests in a row do not make him come and go.

`client` and `text` are needed. The rest is optional: `session`, `label`, `mood` and `kind`, and the
[settings](#settings-and-who-decides). With `"wait": false` the answer comes at once, as `{"how": "waiting"}`. Several
requests of one client wait in line.

**The host has to run.** It does while a Claude session with this plugin is open. A program can also start
it; when it runs already, the new one leaves at once:

```powershell
& "$HOME\.claude-speech\venv\Scripts\python.exe" C:\path\to\spokenreplies\host\host.py "$HOME\.claude-speech" --start
```

It ends five minutes after the last client has gone.

## Staying connected

A program that wants to show that it is at work, or to hear about clicks, stays connected. It opens one
request that goes on, and sends others beside it.

```mermaid
sequenceDiagram
    participant P as Your program
    participant H as Host
    participant A as Avatar

    P->>H: POST /v1/connect {"protocol": 1, "client": "build watcher"}
    H-->>P: {"ev": "welcome", "connection": "…"} and the answer stays open
    P->>H: POST /v1/messages open
    H->>A: appears and greets
    H-->>P: opened
    P->>H: state: working
    H->>A: works
    P->>H: say
    H-->>P: speaking, then done
    P->>H: close
    H->>A: leaves
```

1. `POST /v1/connect`. The answer does not end: each line is one event in JSON. An empty line now and then
   only says that the host is still there.
2. Take `connection` from the first event. It is a secret that stands for you.
3. Send everything else to `POST /v1/messages`, with the header `Authorization: Bearer <connection>`. The body
   is one message or a list of them. The answer lists what was refused, and why: `{"errors": []}` is good.
4. End the first request, or just end your program, and you are gone. Your avatars wait ten seconds in case
   you come back, and then leave.

Every `POST` needs `Content-Type: application/json`.

Is your program an AI? [ai/README.md](../ai/README.md) has a skill and an MCP server, ready to use.

Two complete examples: [a build watcher in Python](../examples/build_watcher.py) and
[a kitchen timer in Node](../examples/timer.mjs).

### Sessions

A **session** is one thing that you are represented by: an avatar or only a voice, with settings and a turn of
its own. Most programs need one. A program that runs several agents can open one for each.

You choose its key, such as `nightly` or `researcher`. Use the same key every time, and the session keeps what
the person chose for it, for 90 days after it was last used. Do not put anything private in it: it becomes part
of a file name.

## Messages

Each has `cmd`. Those about a session have `session`, which you can leave out while you have only one.

| `cmd` | Fields | What it does |
|---|---|---|
| `open` | `session`, `label`, `listens`, `confirm`, settings | Opens a session, or changes how it was opened. `session` is `main` if left out. `label` is shown in the avatar's menu |
| `state` | `doing` | What goes on: `idle`, `working`, `background`, `waiting` (for the person), `failed` or `hello` |
| `say` | `text`, `mood`, `kind`, `id`, `quietly` | Says it, when it is your turn. `id` is anything you like, and comes back in the events. With `quietly` it is only shown in the bubble, if there is one |
| `remark` | `occasion`, `id` | One of the avatar's own lines: `hello`, `permission`, `start`, `aside`, `answer`, `voice`, `goodnight` and [others](../avatars/README.md). Without such a line, nothing happens |
| `stop` | | Drops everything this session is saying or still had to say |
| `choose` | settings | The person chose this in your program, for this session. It is kept |
| `reset` | | Forgets what the person chose for this session |
| `close` | | The avatar leaves. What was chosen is kept |

- **`mood`** is one of `happy`, `surprised`, `sorry`, `proud`, `curious`, `sheepish`, `determined`, `worried`,
  or left out. An avatar without that face keeps his usual one.
- **`kind`** is `speech`, or `thought` for something said to himself. The person can have thoughts shown but not
  spoken.
- **`doing: working`** also gets a human voice ready, so that the first words come faster. Repeat it every minute
  or so during long work: after two hours without a word the avatar no longer believes it.

## Events

| `ev` | Fields | What happened |
|---|---|---|
| `welcome` | `protocol`, `connection`, `avatars` | You are connected. `avatars` lists the `id` and `name` of each |
| `opened` | `session`, `avatar`, `character`, `settings` | The session is there, with what counts for it now |
| `speaking` | `session`, `id` | This `say` can be heard now |
| `done` | `session`, `id`, `how` | It is over: `spoken`, `read` (in the bubble only), `stopped` or `failed` |
| `clicked` | `session`, `id` | The person clicked the avatar to silence him |
| `heard` | `session`, `text`, `isSure` | The person said this to the avatar: see [below](#being-spoken-to) |
| `settings` | as `opened` | The person changed something, here or in the avatar's menu |

Ignore events and fields you do not know: there will be more.

## Being spoken to

Open a session with `"listens": true`, and a click on its avatar lets the person speak to your program:

```json
{"ev": "heard", "session": "tea", "text": "Five more minutes, please.", "isSure": null}
```

- It needs an avatar, and a model that the person has chosen under **Talking to Claude** in the settings panel.
  Until then a click teases the avatar, as it does with programs that do not listen.
- With `"confirm": 3` in `open`, the words are first shown for three seconds, at most ten. `isSure` is then `true`,
  or `false` when the person clicked in that time: they do not want it done just like that, so ask, or let them
  correct it.
- Only the person opens the microphone, with a click or by calling the avatar. There is no message for it, and you get the words, never the sound.
- Speech is misheard now and then. Do nothing that cannot be undone on the strength of it.

## Settings, and who decides

| Setting | Values |
|---|---|
| `avatar` | An `id` or name, `"none"`, or a plain voice such as `"voice:bf_emma"` |
| `voice` | `"bleep"` for mumbling, one of Kokoro's voices such as `"am_puck"`, or `""` for the avatar's own |
| `speed` | 0.5 to 2 |
| `style` | One of the avatar's styles, when he was drawn in several, or `""` for his usual one |
| `show` | `both`, `voice`, `bubbles` or `silent thoughts` |
| `hideAfter` | Minutes without anything happening until he leaves; 0 is never |

In `open` and `say` these are **suggestions**. What counts is, in this order:

1. what the person chose for this session, in your program with `choose` or in the avatar's right-click menu
2. what you suggest
3. what the person chose for all sessions

So suggest what suits your program, or nothing at all to look like the rest. Use `choose` only when the person
really picked something. A client cannot change the settings of all sessions.

## Speaking in character

The host speaks your text as it is. If your program words things with a language model, let the avatar's
character shape them. `opened` and `settings` bring it along:

```json
{"name": "Quill", "manner": "A courteous old scholar …", "examples": [{"claude": "The tests pass.", "says": "One gathers the tests have passed."}]}
```

Put `manner` and a few `examples` last in your instructions, and keep facts, numbers and bad news as they are.
`hooks/haiku.ts` shows how the Claude plugin does it. Without a model, `remark` lets him greet or announce
something in his own words.

[avatars/README.md](../avatars/README.md) describes how to make an avatar of your own. Put it in
`~/.claude-speech/avatars`, and every client can use it. A client cannot bring pictures along itself.

## Good manners

- Say what matters, in a sentence or two. Everyone waits for their turn while you speak.
- Send `stop` when what you said is out of date.
- Take `clicked` as "enough", and do not say it again.
- Leave with `close` when you are done, instead of only disconnecting.
- Do not send secrets: everything is spoken and shown on the screen.

There are limits: 8 sessions to a connection and 64 in all, 200 sentences waiting for a session, 20 000 letters to
a `say`, and 64 KB to a request.

## When it does not work

| What you see | What it means |
|---|---|
| Connection refused | The host does not run, or port 47800 was taken and it uses the next free one: look at `port` in `~/.claude-speech/host.json` |
| 403 `websites are not allowed` | The request came from a web page, or your library sends an `Origin` header |
| 403 `wrong address` | Use `127.0.0.1` or `localhost`, with the port |
| 401 `connect first` | The connection has ended, or the header is missing |
| 409 | `connect` or `say` was refused; the answer says why |
| 415 | `Content-Type: application/json` is missing |
| `closed` | There is no such session; `open` it first |
| `taken` | Another connection has this session open |
| Connected, but silent | See `~/.claude-speech/speech.log` |

[SECURITY.md](../SECURITY.md) tells who can use the host and what that means.
