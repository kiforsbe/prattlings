---
name: make-avatar
description: Make a new desktop avatar for Prattlings - a character who speaks for Claude, or one that stands for the person - from a picture or only from words. It is drawn, animated with thirteen faces, given a voice and a character, and put in the menu. Use when the person wants a new character for Claude, an avatar of themselves or of their pet, or wants to change one that was made this way.
---

# Make an avatar

You lead the person from a picture or an idea to a finished avatar on their desktop. The pictures are drawn by an online
image model through the Codex CLI. Every picture takes about a minute and counts against their plan, fourteen in all, so
**they see and approve one portrait before the other thirteen are drawn**.

The scripts are in `${CLAUDE_SKILL_DIR}/scripts`. Run them with `uv run`, which fetches what they need.
Work in `~/.claude-speech/drawings/<id>`, where `<id>` is short, in lower case, and none of `robot`, `owl`, `cat`, `tabby`, `octopus`.

## 1. Find out who it is

Look at the picture if there is one. Then settle these, asking only what you cannot tell, all in one go:

- **From what?** Words alone are enough: "a grumpy old lighthouse" is a start, and you invent the rest with them. Or from a picture: a photo, a
  drawing of their own, a toy. It goes beside `character.json` and is named there under `photo`. Both work for both kinds of avatar.
- **For whom?** A character that speaks for Claude, as Baron Soot does, or an avatar of the person themself. Take the first unless they speak of
  themselves. The second needs no lines, voice or
  manner, so skip step 4 and its interview except for the name, and is installed with `--person`.
- **Style**: show them `${CLAUDE_SKILL_DIR}/styles.png`, one character in every style, and let them name one to three. Their own words work too,
  as "like an old woodcut". The styles: `ink` (as the cats), `pixel` (as the robot and the owl), `clay`, `comic`, `flat`, `anime`, `crayon`, `plush`.
- **Character** in a few words, and a name. Suggest two or three that fit. The rest of the character comes later, in step 4.

**Before a photo leaves the computer, ask.** Say plainly that it is sent to OpenAI's image model, and wait for a yes. A
description in words is the alternative: write it from what the person tells you. If somebody else is in the photo, ask
whether that person agrees. For a child, work from a description without the photo.

The result is a friendly drawn character, not a realistic copy. Keep what makes them recognizable, such as hair, glasses, beard or
a favourite hat. Do not exaggerate looks, and leave out scars, weight, age and the like unless they ask for them. Clothes are
everyday ones. Do not make an avatar that mocks a real person, or passes for one in public life. For characters from films and games,
offer something original in the same spirit.

## 2. A preview, and their yes

Write `character.json` in the work folder:

```json
{
  "who": "an old, slightly scatterbrained wizard with a long white beard and a crooked purple hat",
  "look": "A tall soft hat with golden stars, bushy white eyebrows, a round pink nose, lively eyes. One hand holds a short wand low beside the body.",
  "fixed": "hat, nose, ears, moustache and beard",
  "free": "both arms, hands and the wand",
  "background": "green",
  "gestures": { "asleep": "hands folded on the chest, the wand hangs down limply" }
}
```

| Field | |
|---|---|
| `who`, `look` | Who it is, and all of the first picture. One or two typical details do more than many |
| `fixed` | What must be the same in every picture. Always the hair, ears, and whatever is worn on the head |
| `free` | What moves with a feeling: arms, hands, a tail |
| `style` | The name of a style, or your own description of one. Without it, `ink` |
| `facing` | `front`, or `right`: turned a little that way, to talk to somebody beside them. Best for an avatar of the person, who stands on the left. It can be mirrored, so there is no `left` |
| `background` | `magenta`; `green` when there is pink, red-violet or purple in the figure |
| `photo` | Optional, the name of a picture beside this file. **It is sent to the image model** |
| `hand` | Optional: what it holds a megaphone with, when that is no hand, such as `paw` or `wing` |
| `gestures` | Optional, for a feeling that this body shows in its own way. The names are those of the faces below |

Draw it once, or once in each style they are torn between, and make the preview:

```
uv run "${CLAUDE_SKILL_DIR}/scripts/draw.py" <folder> first --styles ink clay
uv run "${CLAUDE_SKILL_DIR}/scripts/sheet.py" <folder> --portraits
```

Without `--styles` it is one picture in the style of `character.json`. Drawing takes a minute or two, so run it in the background. Then look at the
pictures yourself: the mouth is closed, whole and has room below it, both eyes are clear, the edge is hard, the background is flat, and nothing
is cut off but the bottom. Draw a faulty one again before you show it.

Show the person `portraits.png`: each portrait cut out and as large as it will be on the desktop, on light and on dark. Ask which one, and what to change.
**Go on only after a clear yes to one portrait.** Nothing else is drawn before that. If they want changes, edit `character.json`, draw again with
`--again` (the old one is kept as `first-old.png`) and show the preview again, as often as they like. Then take the one they chose:

```
uv run "${CLAUDE_SKILL_DIR}/scripts/draw.py" <folder> pick clay
```

`pick` is only for portraits drawn with `--styles`.

## 3. The faces

```
uv run "${CLAUDE_SKILL_DIR}/scripts/draw.py" <folder> faces
uv run "${CLAUDE_SKILL_DIR}/scripts/sheet.py" <folder>
```

The first draws `open, blink, up, worried, happy, surprised, sorry, proud, curious, sheepish, determined, asleep, megaphone`, three at a time,
about five minutes in all: in the background. It skips those that exist, so run it again after a failure.
The second finds the mouth, lines the pictures up and writes `sheet.png`, `preview.png` and the picture part of `avatar.json`.
Pixel art is made coarse by itself with the style `pixel`; for your own words for pixel art, add `--pixels`.

Look at `preview.png`, where each face stands with the mouth closed and open:

| What you see | What to do |
|---|---|
| The head has another size, tilt or hat in one of them | `draw.py <folder> faces <name> --again` |
| A piece of a wrong eye or cheek beside the open mouth, everywhere | `open` changed more than the mouth: draw `open` again |
| The same, but in one face only | Draw that one again |
| Holes, or a coloured rim | The figure has the background's colour: change `background`, and start again from `first` |
| A feeling that is hard to read when small | Give it a clearer entry in `gestures`, and draw it again |

Draw the same picture again twice at most, then show the person what you have. Show them the preview.

## 4. The character

**Interview the person first.** They know things about this character that no picture shows, and their answers are what makes it theirs. The
best moment is while the faces are being drawn, as that takes minutes anyway.

Ask three or four questions at a time, in two rounds at most, with a tool for questions if you have one. Ask only what you do not know yet. Offer
two to four answers for each, made up for **this** character and not from a list, and let them answer in their own words, or leave it to you.
Pick those that would change the most:

| About | For example | Goes into |
|---|---|---|
| Nature | When somebody interrupts it: does it sulk, forgive, or plot? | `leans`, `manner`, `pokes` |
| Wish | What does it want most in life, and what stands in the way? | everything, above all `lines` |
| Mistake | What does it firmly believe that is wrong? What does it take a computer for? | `examples`, `banter` |
| Speech | How does it talk, and is there a word it cannot stop using? | `manner` |
| Towards them | What does it call the person, and what does it think of them? | `lines`, `pokes` |
| The others | Whom of the other avatars does it get on with, and whom not? | `leans`, `banter` |
| Voice | Mumbling, or a human voice? Deep or bright, British or American? | `voice`, `human` |
| Small things | Its favourite food, what it is afraid of, what it is secretly good at | `banter`, `mutter` |
| Limits | Is there anything it should never joke about? | everything |

For a pet, ask what it really does: where it sleeps, what it steals, what it does when the door bell rings. For a character after somebody they know, ask
only for what that person would laugh at too. What they tell you stays in the avatar's files on this computer. If they would want
to share the avatar later, keep private things such as full names and places out.

Then tell them in three or four sentences who it has become, with two lines it would say, and ask whether that is right. Write the rest only
after that. If they said "you decide", decide, and still show those sentences.

Add to `avatar.json`; `sheet.py` keeps what you add, except `poses`. `${CLAUDE_SKILL_DIR}/../../avatars/README.md` explains every field, and
`avatars/cat/avatar.json` beside it is a good one to learn from. Write all of it in English, as the voices speak nothing else well.

- `name`, `about`, `nicknames`: two words or three syllables are heard best.
- `voice`: `"bleep"` for mumbling, with `mumble` as its name and `bleep` for its sound, or a Kokoro voice. `human`: the Kokoro voice that suits.
- `manner`: up to 400 letters. How the character talks, with two or three things it would say, not a list of adjectives.
- `examples`: five, with a long answer, bad news and a question among them. Facts, numbers and questions stay as they were. These do more
  for the character than anything else.
- `lines`: every occasion, six to ten each. `start`, `aside` and `answer` are two or three words. Every `permission` line says that permission is needed.
- `banter`: its lines for the scenes of `${CLAUDE_SKILL_DIR}/../../host/banter.json`, which says what every beat means. Write every beat of every scene, as
  it may play either part with anybody, and about five lines for `tops it` and `wonders`. Answer what the beat before means, never the
  other's actual words. `leans` makes branches likelier or rarer, by its nature: a proud one `brushes off`, a warm one `joins in`.
- `pokes`: four to six rounds of four lines, each round another temper, most ending with a `show`.
- `leaves`: the way out that suits.

Funny comes from a point of view: what does this character want, and what do they misunderstand? No line should fit another avatar
as well. Teasing is fine, hurting is not.

## 5. Install and show

```
uv run "${CLAUDE_SKILL_DIR}/scripts/install.py" <folder> --as <id>
python "${CLAUDE_SKILL_DIR}/../../ai/speak-aloud/speak.py" --client "New avatar" --avatar <id> --mood happy "Hello! How do I look?"
```

**The same character in another style:** make its pictures in a folder of their own, with a preview and a yes as before, and add them. The words and the
voice are shared, so skip step 4:

```
uv run "${CLAUDE_SKILL_DIR}/scripts/install.py" <other folder> --as <id> --style anime
```

The person then chooses under **Style** in the avatar's right-click menu, or in the settings panel.

**For an avatar of the person themself**, add `--person`, and do not run `speak.py`: this one speaks for nobody. It comes up across from the avatar they
talk to, shows what they say in its bubble, and leaves a little later. It is chosen under **You** in the settings panel. It should be drawn with
`"facing": "right"`.

`install.py` says what is wrong, and what could be better. Fix the first, and the second too if it is
little work. `--replace` overwrites one that is there: only when the person wants it changed.

Another avatar appears and speaks. Then tell the person that it stands in the avatar menu after their next message, that right-clicking it
offers its voices, and where the drawings are, about 25 MB that they may delete. Ask whether anything should be different.
