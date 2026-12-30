# Changelog

Notable changes to Spoken replies are recorded here.

## [Unreleased]

### Added

- The voice of an avatar can be changed from its right-click menu.
- An avatar can be heard, read, or both, or think in silent bubbles.
- Every session has its own head. They stand in a stack with the speaker in front, or each in his own place.
- Avatars react to being clicked, in different tempers, with funny sounds and a special reaction at the end.
- Each avatar has a character: his own lines for many occasions, his own noises, and his own way of wording Haiku's summaries.
- Two cats: Baron Soot, sarcastic and black, and Biscuit, a cuddly tabby. They meow, purr and knock things off the edge. The robot is now called Sprocket and the owl Quill.
- Every avatar has a mumbling voice of his own and a human voice that suits him, at the top of his Voice menu.
- New avatars appear in the menu after the next message, without a reload.
- The settings panel can give answers and thoughts to another Claude model than Haiku, and says what each costs.
- Every setting can be global or for one session, which can be reset to the global ones.
- The avatars' characters are much stronger: Haiku gets examples of how each one talks, and words spoken as written get a few of his own in front.
- An avatar dozes off and leaves when nothing happens in his session, each in his own way, and comes back when something does. The time is in the settings, and his right-click menu can send him to sleep at once.
- An avatar shows that Claude is working, that something still runs in the background, or that he sleeps, and never sleeps while there is work.
- Plain voices can be picked in the Avatar menu, for each session.
- Avatars are dragged with Ctrl held down, so that a click never shifts them.

### Changed

- The button row holds only Replies, Avatar, Settings and Read all. Thoughts, When, the voice, the speed, what to show are in a settings panel.
- "Make default" is no longer a button: it is the avatar under **Global** in the settings panel, and **Make him the default** in the avatar's own menu.

### Fixed

- Starting an avatar no longer opens a command window.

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
