# Avatars

An avatar is a folder with an `avatar.json` and one picture. The plugin lists every folder it finds
here and in `~/.claude-speech/avatars`, so a new one needs no code: copy `robot`, change it, and
send a message. A folder in `~/.claude-speech/avatars` with the same name takes the place of
one from here, and survives updates.

```
avatars/
  robot/
    avatar.json
    sheet.png
```

## avatar.json

| Field | Meaning |
|---|---|
| `format` | Always `1`. |
| `name` | As shown in the menu, up to 20 letters. |
| `voice` | `"bleep"`, or a Kokoro voice such as `"af_heart"` or `"bm_george"`. The full list is in the plugin's settings. |
| `mumble` | What his mumbling is called in his Voice menu, such as `Hoot-talk`. |
| `human` | His human voice, a Kokoro one that suits him. It stands beside his mumbling at the top of his Voice menu. |
| `bleep` | Only for the bleep voice, all optional: `pitch` in Hz (50 to 600), `letter` and `grunt` in seconds for each letter and syllable, `mouth` (0.4 to 2.5, higher sounds smaller), and for cats `meow` and `purr` (0 to 1). |
| `image` | The picture sheet: PNG with fully solid or fully clear pixels. |
| `things` | Optional, for `knock`: a PNG with a row for each thing he may break, in eight square pictures that turn it clockwise. |
| `cell` | `[width, height]` of one picture in the sheet. |
| `still` | Rows at the bottom that stay put while the rest breathes. |
| `head` | `[x, y]` in the cell where the speech bubble points. |
| `poses` | See below. |
| `manner` | Optional: his character in a sentence or two, up to 400 letters. Examples of how he talks work better than adjectives. Haiku words the summaries as he would; facts stay as they are. |
| `examples` | Optional but it helps most: up to six `{ "claude": …, "says": … }`, what Claude wrote and how he would say it, with a feeling before each sentence. Include a long answer, bad news and a question. |
| `lines` | Optional: what he says on other occasions. See below. |
| `leaves` | Optional: how he goes when his session is quiet, and comes back. `by` is `sink`, `fly`, `stroll` or `bounce`; `face` is his pose meanwhile. |
| `pokes` | Optional, what he does when clicked. See below. |
| `about`, `credit` | For people who read the file. |

## The sheet

Two columns: mouth closed and mouth open. One column also works; then the mouth does not move.
Each row is one picture, counted from 0. The figure stands on the bottom edge of its cell.

## Poses

```json
"working": { "rows": [4, 5], "seconds": 0.7, "blink": [1], "move": "sway" }
```

`rows` are shown in turn, `seconds` each. `blink` is a row shown for a moment now and then. `move`
is `hop`, `cheer`, `shake`, `droop`, `nod` or `sway`. Only `idle` is required; a missing pose falls
back to it.

| Pose | When |
|---|---|
| `idle`, `asleep` | Nothing to do; nothing for five minutes |
| `hello` | A session starts, or the avatar is chosen |
| `working` | Claude is busy, or something it started still runs |
| `curious` | Claude needs an answer |
| `worried` | A reply ended in an error |
| `happy`, `surprised`, `sorry`, `proud`, `curious`, `sheepish`, `determined`, `worried` | Haiku picks one for each sentence, with Replies or Thoughts on Smart |

## Pokes

```json
"pokes": [
  [
    { "say": "Hee hee! That tickles!", "mood": "happy" },
    { "say": "Hoo hoo! I give up!", "mood": "happy", "show": "tumble", "bits": "stars" }
  ]
]
```

A list of rounds, each one temper: ticklish, grumpy, flattered. One is picked by chance, and each
click brings its next line. After nine quiet seconds, or at the end, another round begins. `mood`
is a pose. `show` is a special reaction, `tumble` (upside down), `spin`, or `knock` (he pushes one of his `things` off the edge, with the pose in
`push` on his face, and speaks when it breaks), and `bits` is what flies
off him meanwhile: `hearts`, `stars`, `sparks` or `feathers`.

## Lines

```json
"lines": { "lifted": [{ "say": "Whee! I'm flying!", "mood": "happy", "sound": "whirr" }] }
```

The same kind of lines, for `hello` (he is chosen in the menu), `permission` (Claude needs it: say so
in every line), `voice` (he tries another voice), `lifted` (dragged), `hanging` (turned upside down),
`goodnight` (sent to sleep)
`woken` (clicked while asleep), and for a few words before Claude's own when those are spoken as
written: `start` (the first line of a turn), `aside` (a line in between), `answer` (with Replies on Basic). Give each at least six; those he used lately wait their turn.
All but `lifted`, `hanging`, `goodnight` and `woken` are said by the plugin and play no `sound`.

## Sounds

`sound` is played first: a `.wav` in the avatar's folder, or one from `speaker/sounds`, named without
the ending: `beeps`, `whirr`, `screech`, `giggle`, `laugh`, `hoots`, `hmph`, `boing`, `pop`, `squeak`, `honk`, `flutter`, `tumble`,
`whirl`, `clatter`, `sparkle`, `feathers`, and for cats `meow`, `mrow`, `mrrp`, `mrrps`, `purr`, `hiss`, `scrape`, `smash`. `tools/make-sounds.py` makes them.

How the two characters here were drawn: `tools/art/make-avatars.py` and the prompts beside its
pictures in `tools/art/source`.
