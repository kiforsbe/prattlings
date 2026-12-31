"""What idle avatars say to each other now and then, by chance. Anything real ends it at once: see Banter.stop() and who calls it.

banter.json has the scenes. Each is a tree: what is meant by a beat, and which ones can follow, with their chances. Two take
turns, unless a beat is "by" "another", who has listened so far, or by "each" of the others, one after the other. Whoever is
next picks the branch by chance and by his nature ("leans" in his avatar.json). The branches under "any"
fit every scene. How he puts a beat is his own too ("banter"), so any two can play any scene that both know. A scene can run in
circles where it says "deep"; that is rare, and the only way to a long one. One who is alone has his lines for "mutter".
"""
import random
import time

from looks import SCENES

KIND = "banter"
TURN = "!banter"  # in place of a session: it is one conversation, in the order it was written
EVERY = {"sometimes": 240, "often": 60, "silent": 240}  # seconds between two conversations, on average
QUIET = 45  # seconds that nobody has said or done anything
ENDS = 30 * 60  # seconds without anything real, and the room is empty
DEEP, DEEPEST = 1 / 8, 12  # how often a scene that can go off the deep end does so, and how many beats it may have then
LONGEST, GOES_ON = 6, 0.15  # beats otherwise; and how often one scene leads to another
MOST_IN_ONE = 5  # avatars in one scene
AT_WORK = ("working", "background")


class Banter:
    def __init__(self, host):
        self.host, self.round, self.checked = host, 0, time.monotonic()
        self.is_covered = False  # a game, a film or a presentation fills the screen
        self.has_met = False  # two stand face to face
        self.lately, self.scenes = [], []  # lines and scenes that were heard lately

    @property
    def how(self):
        return self.host.choices.of().get("banter", "off")

    def stop(self):
        """Somebody has something real to say or to do."""
        if self.is_going_on:
            self.round += 1
            self.host.turns.drop(TURN)
        self.part()

    def part(self):
        """Back to where they stood before."""
        if self.has_met:
            self.has_met = False
            self.host.screen.send({"do": "chat", "sessions": None})

    @property
    def is_going_on(self):
        return self.host.turns.holder == TURN or self.host.turns.count(TURN) > 0

    def who_can(self):
        """The sessions whose avatars stand around with nothing to do, one for each avatar; nobody while somebody works."""
        there = [one for one in self.host.sessions.values() if one.look and not one.is_away]
        if any(one.doing == "working" for one in self.host.sessions.values()):
            return []
        return list({one.look.id: one for one in there if one.doing not in AT_WORK}.values())

    def may_begin(self, now):
        host = self.host
        if self.how not in EVERY or self.is_covered or host.choices.are_hidden or host.listening.ear or host.turns.is_held(now):
            return False
        last = max((one.since for one in host.sessions.values()), default=0)
        return now - host.last_spoken > QUIET and QUIET < time.time() - last < ENDS

    def check(self, now, chance=random.random):
        """Every now and then, from the host's loop."""
        passed, self.checked = min(5, now - self.checked), now
        if not self.is_going_on:
            self.part()
        if self.may_begin(now) and chance() < passed / EVERY[self.how]:
            self.begin()

    def begin(self):
        """Returns what is said, as (session, line)."""
        talk = self.pick(self.who_can())
        if len(talk) > 1:  # who begins steps out and faces the others
            self.has_met = True
            self.host.screen.send({"do": "chat", "sessions": list(dict.fromkeys(session.id for session, _ in talk))})
        for session, line in talk:
            self.host.speak(session, {"text": line["say"], "mood": line.get("mood"), "kind": KIND, "quietly": self.how == "silent"}, self)
        return talk

    def pick(self, present):
        """What is said, as (session, line): a scene for some of these, or a line of the only one."""
        if len(present) == 1:
            line = present[0].look.line("mutter", self.lately)
            return self.remember([(present[0], line)] if line else [])
        everybody = random.sample(present, len(present))
        talk = self.play(everybody)
        if len({session.id for session, _ in talk}) == 2 and len(talk) <= LONGEST and random.random() < GOES_ON:
            last, before = talk[-1][0], talk[-2][0]
            talk += self.play([before, last, *(one for one in everybody if one not in (before, last))])
        return talk

    def play(self, everybody):
        """One scene, none that was played lately if possible, from its first beat to wherever chance leads. The first begins."""
        casts = {}
        for name, beats in SCENES.items():
            cast = [one for one in everybody if name in one.look.scenes]
            is_for_all = any(beat.get("by") == "each" for beat in beats.values())
            if name != "any" and everybody and cast[:1] == everybody[:1] and len(cast) >= (3 if is_for_all else 2):
                casts[name] = cast
        if not casts:
            return []
        scene = random.choice([name for name in casts if name not in self.scenes] or list(casts))
        self.scenes = [*self.scenes, scene][-(len(SCENES) // 2):]
        cast, talk, is_deep = casts[scene], [], random.random() < DEEP
        beat, speaker, listener = next(iter(SCENES[scene])), cast[0], cast[1]
        while beat:
            if self.about(scene, beat).get("by") == "each":
                for one in cast[1:MOST_IN_ONE]:
                    talk.append((one, self.line(one, cast[0], scene, beat, talk)))
                speaker, listener = talk[-1][0], cast[0]
            else:
                talk.append((speaker, self.line(speaker, listener, scene, beat, talk)))
            others = [one for one in everybody if one not in (speaker, listener)]
            beat, following = self.next_beat(scene, beat, listener, others, talk, is_deep)
            speaker, listener = following, speaker
        return self.remember(talk)

    @staticmethod
    def about(scene, beat):
        return SCENES[scene].get(beat) or SCENES["any"][beat]

    def next_beat(self, scene, beat, one, others, talk, is_deep):
        """(what follows, who says it); None when it ends there. `one` has just been spoken to, the others only listened."""
        found, chances, who = self.about(scene, beat), {}, {}
        for name, chance in found.get("then", {}).items():
            by_another = name != "end" and self.about(scene, name).get("by") == "another"
            who[name] = (random.choice(others) if others else None) if by_another else one
            if who[name] and (name == "end" or self.unsaid(who[name], scene, name, talk)):
                chances[name] = chance * who[name].look.leans.get(name, 1)
        circle = found.get("deep")
        if is_deep and circle in chances and len(talk) < DEEPEST - 2:
            return circle, one
        if len(talk) >= LONGEST - 2:  # it is time to come to an end
            chances = {name: chance for name, chance in chances.items() if name not in (circle, "chimes in")}
        picked = random.choices(list(chances), list(chances.values()))[0] if sum(chances.values()) > 0 else "end"
        return (None, one) if picked == "end" else (picked, who[picked])

    def ways(self, one, scene, beat):
        return one.look.scenes[scene].get(beat) or one.look.scenes.get("any", {}).get(beat, [])

    def unsaid(self, one, scene, beat, talk):
        """How he can put it without repeating himself in this talk."""
        said = [line["from"] for _, line in talk]
        return [way for way in self.ways(one, scene, beat) if way["say"] not in said]

    def line(self, one, other, scene, beat, talk):
        ways = self.unsaid(one, scene, beat, talk) or self.ways(one, scene, beat)
        way = random.choice([way for way in ways if way["say"] not in self.lately] or ways)
        return {**way, "from": way["say"], "beat": beat, "say": way["say"].replace("{name}", other.look.name)}

    def remember(self, talk):
        self.lately = [*self.lately, *(line.get("from", line["say"]) for _, line in talk)][-60:]
        return talk
