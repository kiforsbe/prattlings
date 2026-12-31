# Avatars

An avatar is a folder with an `avatar.json` and a picture sheet. The plugin lists every folder it finds
here and in `~/.claude-speech/avatars`, so a new one needs no code: copy `robot`, change it, and
send a message. A folder in `~/.claude-speech/avatars` with the same name takes the place of
one from here, and survives updates.

Or let Claude make one: say "make me an avatar" and give it a picture or a description.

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
| `nicknames` | Optional: up to six other names he comes to when he is called, as `["Kitty Cat"]`. Two words or three syllables are heard best; for a word that people say often, put `Hey` in front, as in `"Hey Robot"`. |
| `mumble` | What his mumbling is called in his Voice menu, such as `Hoot-talk`. |
| `human` | His human voice, a Kokoro one that suits him. It stands beside his mumbling at the top of his Voice menu. |
| `bleep` | Only for the bleep voice, all optional: `pitch` in Hz (50 to 600), `letter` and `grunt` in seconds for each letter and syllable, `mouth` (0.4 to 2.5, higher sounds smaller), and for cats `meow` and `purr` (0 to 1). |
| `image` | The picture sheet: PNG with fully solid or fully clear pixels. |
| `things` | Optional, for `knock`: a PNG with a row for each thing he may break, in eight square pictures that turn it clockwise. |
| `cell` | `[width, height]` of one picture in the sheet. He stands in its middle, on its lower edge. Draw him about as large as the others here, some 230 high, and give wide poses a wider cell. |
| `still` | Rows at the bottom that stay put while the rest breathes. |
| `scale` | How many pixels of the picture make one of `cell`, 1 without it. Best is 2: then he is sharp in every size. All other measures stay as they are. |
| `thingsScale` | The same for `things`. |
| `head` | `[x, y]` in the cell where the speech bubble points. |
| `poses` | See below. |
| `person` | `true` when he stands for the person: then he is chosen under **You**, and nobody else can use him. His words, voice and pokes are not used. |
| `facing` | Optional: `"left"` when he was drawn looking that way. The person's avatar and the other one look at each other. |
| `style`, `styles` | Optional, when he was drawn in several ways. See below. |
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
| `megaphone` | Now and then while he speaks, when the person's avatar sits across the screen. It hides his mouth, so both columns are the same |
| `happy`, `surprised`, `sorry`, `proud`, `curious`, `sheepish`, `determined`, `worried` | Haiku picks one for each sentence, with Replies or Thoughts on Smart |

## Styles

```json
"style": "plush",
"styles": { "anime": { "image": "style-anime.png", "cell": [240, 240], "head": [118, 20], "poses": { "idle": { "rows": [0] } } } }
```

The same character, drawn in another way. `style` names the usual one, which the fields above describe. Each of `styles` has an
`image`, `scale`, `cell`, `still`, `head`, `poses` and `things` of its own; what it leaves out is as usual. Names are in lower case. The person
chooses one under **Style** in his menu or in the settings panel. His name, words and voice stay the same.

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
click brings its next line. After nine quiet seconds, or at the end, another round begins.

| Field | Meaning |
|---|---|
| `say`, `mood` | The words, and the pose he takes |
| `sound` | A noise that comes first. See below. |
| `show` | A special reaction: `tumble` (upside down), `spin`, or `knock` (he pushes one of his `things` off the edge and speaks when it breaks) |
| `push` | For `knock`: the pose he takes while he pushes |
| `bits` | What flies off him during `tumble` or `spin`: `hearts`, `stars`, `sparks` or `feathers` |

## Lines

```json
"lines": { "lifted": [{ "say": "Whee! I'm flying!", "mood": "happy", "sound": "whirr" }] }
```

The same kind of lines, for other occasions. Give each at least six; those he used lately wait their
turn.

| Occasion | When | `sound` |
|---|---|---|
| `hello` | He is chosen in the menu | no |
| `permission` | Claude needs permission; say so in every line | no |
| `voice` | He tries another voice | in his own menu only |
| `start` | Before the first line of a turn, which is spoken as written | no |
| `aside` | Before a line in between, with Thoughts on All | no |
| `answer` | Before an answer, with Replies on Basic | no |
| `misheard` | You spoke to him, and he understood nothing | no |
| `lifted`, `hanging` | He is dragged, or turned upside down | yes |
| `goodnight`, `woken` | He is sent to sleep, or clicked while asleep | yes |
| `mutter` | He is alone and nothing happens, with **Banter** on | no |

## Banter

```json
"leans": { "brushes off": 2.5, "joins in": 0.4 },
"banter": {
  "snack": {
    "opens": { "say": "If a bowl came now, {name}, what would be in it?", "mood": "curious" },
    "answers": { "say": "Chicken! And then a nap!", "mood": "happy" },
    "doubts": { "say": "Oh no! That isn't dinner! Dinner is milk!", "mood": "surprised" },
    "settles": { "say": "You can have your bowl over there.", "mood": "happy" },
    "joins in": { "say": "Ooh! Is there any left?", "mood": "happy" },
    "caps it": { "say": "There was! And then there was me!", "mood": "sheepish" }
  }
}
```

What idle avatars say to each other. The scenes are the same for everybody: [banter.json](../host/banter.json) says what each beat
means, and which ones can follow, with their chances. Two take turns, and whoever is next picks the way. With three or
more, somebody else may chime in, and in `vote` and `story` everybody has a line. How they put it
is their own, so any two can play any scene that both know, in either part.

- `leans` is his nature: how much likelier than others he is to take a branch. 1 is as likely, 0 never. `end` is a branch too.
- Write every beat of a scene, or leave the scene out. A beat can be a list of lines, of which one is picked. `tops it` and
  `wonders` need about five, as those can go round and round; `chimes in`, `runs for it` and `goes on` two or three.
- Answer what the beat before **means**, never its words: "Oh no, that isn't dinner!" fits after tuna and after a battery.
- The beats under `any` fit every scene, so they must not name its subject.
- `{name}` is the name of the other one.

## Avatars and other programs

An avatar belongs to nobody in particular: Claude's sessions and [other programs](../docs/CLIENTS.md) use the
same ones, by the name of his folder. What that means for his `avatar.json`:

- `manner` and `examples` go to every client that asks, so that it can word things in his way. Describe the
  character, not Claude. The key `claude` in `examples` is only the plain text before he rewords it.
- `lines` can be used by any client with `remark`. `permission`, `start`, `aside` and `answer` are best kept
  general enough to fit a build or a backup too.
- Clients name moods, and he shows the pose of that name, or his usual one when he has none. So draw all of
  `happy`, `surprised`, `sorry`, `proud`, `curious`, `sheepish`, `determined` and `worried`.

Try him from the command line while a Claude session is open:

```powershell
curl.exe http://127.0.0.1:47800/v1/say --json '{"client": "try", "avatar": "robot", "text": "How do I look?", "mood": "curious"}'
```

## Sounds

`sound` names a `.wav` in the avatar's folder, or one from `host/sounds`, without the ending:

- For anyone: `boing`, `clatter`, `giggle`, `hmph`, `honk`, `laugh`, `pop`, `sparkle`, `squeak`, `tumble`, `whirl`
- For machines: `beeps`, `whirr`
- For birds: `feathers`, `flutter`, `hoots`, `screech`
- For cats: `hiss`, `meow`, `mrow`, `mrrp`, `mrrps`, `purr`, `scrape`, `smash`

How the characters here were drawn: the skill `make-avatar`, with the descriptions in `tools/art/source`. Ideas for more
are in `tools/art/ideas`.
