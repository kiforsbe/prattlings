---
name: speak-aloud
description: Say something to the person out loud, through a small character on their desktop. Use when a long task is finished or has failed, when you are stopped until they answer, when they ask you to say, speak or announce something, or when they asked to be told by voice.
---

# Speak aloud

A character on the person's desktop speaks for you, and shows your words in a bubble. They hear you while they
look at something else, so use it for what is worth looking up for.

## How

Run the script beside this file. It returns at once, and the words wait for their turn.

```
python "<this folder>/speak.py" --client "<your name>" --avatar robot --mood proud "The tests pass, and the fix is in."
```

`<this folder>` is the one this file is in. It prints `waiting` or `spoken` when it worked. Where there is no `python`, use `python3` or `py`; any version from 3.9 will do.
Avoid double quotes and dollar signs in the text, as the command line may take them for its own.

| Option | Value |
|---|---|
| `--client` | Who you are, such as `Codex`. Always the same, so that the person's choices for you are kept |
| the text | In English: the voices speak nothing else well |
| `--avatar` | `robot` (cheerful machine), `owl` (courteous scholar), `cat` (sarcastic), `tabby` (cuddly) or `octopus` (over-eager signalman). Take `robot` unless told otherwise, and the same one every time. The person can choose another, and that counts |
| `--mood` | `happy`, `proud`, `surprised`, `curious`, `sorry`, `sheepish`, `worried` or `determined`; leave it out when none fits |
| `--session` | Only when several of you work side by side: a short name for the task, so that each has a character of its own |

## What to say

- One or two short sentences, the way you would call it across a room. Say the result first.
- Only what they need: it is done, it failed and why, or what you need from them. No progress reports.
- Numbers are fine. No code, paths, links, lists or markdown. Say "the settings file", not its path.
- Never passwords, keys or anything private: others in the room can hear it.
- Say it as well as write it. Your written answer stays complete, since they may not have heard you.
- A question is only a call for attention: ask it in writing too, and wait for the answer there. You cannot hear them.
- Once for each result. If they ask you to be quiet, stop using this skill.

## Examples

| Situation | `--mood` | Text |
|---|---|---|
| A long task is done | `proud` | `The import is finished. All nine hundred rows went in.` |
| It failed | `sorry` | `The build failed. A package is missing, and I need your word before I install it.` |
| You need an answer | `curious` | `I have a question for you before I go on.` |

## When it does not work

- `Not said: the host does not run and could not be started`: Prattlings is not installed here, or never ran. Tell the
  person once in writing, and go on without a voice.
- `Not said: ...` with another reason: it says what to change.

A voice that fails never holds up your work: carry on in writing.
