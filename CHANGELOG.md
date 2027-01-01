# Changelog

Notable changes to Prattlings are recorded here.

## [Unreleased]

### Fixed

- The MCP server no longer offers other AIs the avatar that stands for you.

## [0.8.0] - 2026-12-31

### Added

- **Otto Levers**, an over-eager octopus in a signal box, who pulls first, reads the label after and then says "that was me". He comes in two styles, clay and comic.
- **Banter**: idle avatars chat with each other now and then, and one who is alone mutters. What they say branches by chance and by their nature, so Baron Soot tends to brush others off and Biscuit joins in. One of them steps out of the stack and faces the others, and with three or more somebody may chime in, or all of them vote or tell a story. They stop as soon as Claude works or speaks, or you talk to one of them. It is off until you choose it in the settings panel. Avatars you made can join in: see `avatars/README.md`.
- A medium size for the avatars, between small and large: right-click one and choose **Size**.

### Changed

- All avatars, desks and things are drawn with twice the resolution, so that they are sharp when they are larger. Avatars you made keep working; running the skill's `sheet.py` again on their drawings makes them sharper too.
- When Claude makes an avatar for you, it asks about the character while the faces are drawn: what it wants, what it gets wrong, how it talks. You can always leave it to Claude.

### Fixed

- Avatars made by the skill no longer keep the ends of a wide smile beside the open mouth.
- After an update, a session that is off kept the program of the old version running.

## [0.7.0] - 2026-12-31

### Added

- **Not in this session**, when you right-click an avatar: Claude's leaves and only the voice stays, or yours no longer comes up there. The settings panel and the menu of Claude's avatar bring yours back.

### Changed

- **Off** under **Replies** takes the avatar away too, and the menu **Claude** has it as well. Picking an avatar or a voice there switches the session on again. For an avatar that says nothing aloud, choose **Show**, **Bubbles only**.

### Fixed

- After a restart of the app, a session could be taken for a stranger: its settings panel then said that no model listens, and nothing chosen for all sessions was kept.

## [0.6.0] - 2026-12-30

Spoken replies is now called Prattlings.

### Added

- Talking to Claude: click an avatar and speak, and your words land in the message box of his session, or go to Claude at once. It is off until you choose a model in the settings panel: Moonshine for English, or Parakeet for 25 languages. Both run on your computer.
- Calling an avatar by his name: "Hey Baron Soot, run the tests again." The name chooses the session, and nicknames such as "Your Grumpiness" work too. Off unless you switch on **Comes when called**, as the microphone is then always open.
- Say "ignore that", "never mind", "scratch that" or the like at the end, and what you said is thrown away.
- Other programs can be spoken to as well, with `listens`, and can show something in the bubble without saying it, with `quietly`.
- Making an avatar of your own: ask Claude for one, with a photo, a picture or a description. The new skill `make-avatar` shows a preview in the style you choose, or in several, and once you say yes it draws the faces, writes the character and puts it in the menu. It needs the Codex CLI, and asks before a photo leaves your computer.
- An avatar can be drawn in several styles, such as plush and anime. Choose one under **Style** in his right-click menu or in the settings panel, for one session or for all.
- An avatar of your own, who stands for you: he comes up across from the one you talk to when you speak, looks at him, shows what you say in his bubble, waits for the answer, and leaves a little after it. If that takes long he grows impatient, until he falls asleep or walks off. **Comes up** can also have him there when somebody else speaks, or always. The two sit across the screen, where one of them may pull up a megaphone, or closer at a conference or dinner table, or next to each other, with or without a podcast desk. Choose him under **You** in the settings panel.

### Changed

- The menu **Avatar** above the message box is now called **Claude**, as you can have an avatar too.
- Biscuit, Quill and Sprocket are drawn anew: they sit at a slight angle, as Baron Soot does, and look at the one they talk to.
- All avatars look about equally large, and stand on the same line.
- Avatars that are always on top now stay behind the task bar, which cuts them off where it begins.
- An avatar who comes in from the left edge no longer appears at the right one first.
- Once a model is chosen, teasing an avatar takes Shift and a click.

## [0.5.0] - 2026-12-30

### Added

- Other programs on this computer can have avatars and speak, each with sessions and settings of its own: one web request is enough. Websites are refused. [A guide](docs/CLIENTS.md) and examples in Python and Node show how.
- Other AIs can speak: a skill for those that can run commands, and an MCP server for the others.

### Changed

- One host speaks for all sessions, instead of a speech program for each. The human voice is loaded once, about 230 MB, instead of once for every session, and given back after five quiet minutes.
- Sessions take turns in the order they asked.
- An avatar leaves within ten seconds when the app of his session crashes.
- What an avatar says when he is poked also comes from the host, so his human voice is not loaded a second time for it.
- The avatar, voice, speed, show and hiding time are kept by the host. What you had chosen is taken over. A change in an avatar's right-click menu shows in the settings panel at once.
- The project's folders: `host/` for what is shared, `claude/` for what only the plugin needs.

## [0.4.0] - 2026-12-30

### Added

- Two cats: Baron Soot, sarcastic and black, and Biscuit, a cuddly tabby. They meow, purr and knock things off the edge of the screen. The robot is now called Sprocket and the owl Quill.
- Characters: every avatar has his own lines, noises, gestures and way of wording Haiku's summaries, and puts a few words of his own before what is spoken as written.
- A mumbling voice and a human voice for every avatar, at the top of his Voice menu.
- One head for each session. They stand in a stack with the speaker in front, or each in his own place.
- Avatars react to being clicked, in different tempers, with sounds and a special reaction at the end. They also have something to say when they are dragged, hung upside down or woken.
- Avatars show that Claude is working, that something still runs in the background, or that they sleep.
- Avatars fall asleep and leave when their session is quiet, each in his own way, and come back when something happens. **Send to sleep** in the right-click menu does it at once.
- A settings panel. Every setting can be global or for one session, and a session can be reset to the global ones.
- A choice of model for answers and for thoughts, with what each costs. Haiku stays the default, and helps out when another model fails.
- Speaking speed, and voice, bubbles, both or silent thoughts, can be chosen in the panel; the last also in an avatar's right-click menu, like his voice.
- Plain voices in the Avatar menu, for a voice without a character.

### Changed

- The button row holds only Replies, Avatar, Settings and Read all; the rest moved to the settings panel.
- Avatars are dragged with Ctrl held down, so that a click never shifts them.
- "Make default" is now the avatar under **Global** in the settings panel, and **Make him the default** in his right-click menu.
- Of a long answer, an avatar tells the two or three things that matter most instead of all.

### Fixed

- Starting an avatar no longer opens a command window.
- New avatars appear in the menu after the next message, without a reload.
- Work that was still going on during a reload no longer fails unnoticed.

## [0.3.0] - 2026-12-30

### Added

- Avatars: a clay robot and an owl on the desktop, with twelve expressions each, speech and thought bubbles, and a right-click menu for place, size, mirroring, hanging upside down, staying on top and click-through.
- A bleep voice in the manner of old console games, which needs no speech model.
- Haiku picks a feeling for every sentence.
- Each session can have its own avatar. Own avatars can be added as folders.

### Changed

- The Avatar menu takes the place of the Voice menu; an avatar brings its voice. The voice without one is in the plugin's settings.
- A session keeps its turn for its whole answer.

## [0.2.0] - 2026-12-30

### Added

- A session that is not the selected one counts as out of view, so it speaks by the When choice.
- Setup and verification scripts, and project documentation.

### Changed

- When something else is in view, a spoken line says what it is about.

## [0.1.0] - 2026-12-30

### Added

- Spoken answers, notes and questions with a local Kokoro voice, with 28 English voices.
- Haiku picks what is worth saying and shortens it.
- Awareness of whether the Claude window can be seen.
