"""MAME recordings. The two score processors share a cabinet with one SC-01."""

from collections import deque
from pathlib import Path
import random
import pygame

BANK = Path(__file__).resolve().parents[1] / "assets" / "audio"
# Files with two processors already mixed have a separate channel. This lets
# foreground shots replace each other without restarting a long transition.
PRIMARY = ("goyak_fx", "player_shot", "pzip", "zpip", "ship_shotoff")
SECONDARY = (
    "cnsd",
    "dive",
    "invader_thump",
    "large_invader",
    "laser_shot",
    "galaxian_attack",
    "ship_spiral",
    "fireblast",
    "background_ship",
    "fireball",
)
BOTH = ("player_explosion", "takeoff", "star_spiral", "ship_explosion", "black_hole")
LANES = {
    name: i for i, group in enumerate((PRIMARY, SECONDARY, BOTH)) for name in group
}
LOOPS = {"invader_thump", "large_invader", "galaxian_attack", "background_ship"}
# SPEAKSTART and HITYTBL. The mark on a prefix means GETRANK follows.
START = (0x116D, 0x11D7, 0xB3D4, 0xB3EF, 0x120A, 0xB405, 0xB426, 0xB449, 0xB465, 0x124B)
LOSS = (0x1200, 0x12FC, 0x1317, 0x11F6, 0x122E, 0x12B2)
PREFIXES = {0xB3D4, 0xB3EF, 0xB405, 0xB465, *LOSS[2:]}
RANKS = (0x1264, 0x126B, 0x1274, 0x127B, 0x1284, 0x128D)
FOLLOW = (0x118C, 0x11A8, 0x120A, 0x116D, 0x12DB)


VOICES = sorted(
    {
        *START,
        *LOSS,
        *FOLLOW,
        *RANKS,
        0x115D,
        0x1185,
        0x11C7,
        0x1237,
        0x1243,
        0x1298,
        0x12CE,
        0xA985,
        0xA9A8,
        0xA9C1,
        0xB3BE,
    }
)


def rank_words(rank):
    return (0x1185, RANKS[min(5, rank)])


class CabinetAudio:
    def __init__(self, enabled=True, speech=True, effects=True):
        self.rng = random.Random()
        self.last = {}
        self.words = deque()
        self.delay = 0
        self.paused = False
        self.muted = False
        self.demo = False
        self.bed = 1.0
        self.effects = effects
        self.speech = speech
        self.channels = []
        self.clips = {}
        if not enabled:
            return
        try:
            pygame.mixer.init(frequency=48000, size=-16, channels=2, buffer=512)
            self.channels = [pygame.mixer.Channel(n) for n in range(4)]
            for path in BANK.glob("*/*.ogg"):
                self.clips[path.stem] = pygame.mixer.Sound(str(path))
            expected = set(LANES) | {f"voice_{k:04x}" for k in VOICES}
            missing = expected - self.clips.keys()
            if missing:
                raise pygame.error("Missing clips " + ", ".join(sorted(missing)))
            self.volume()
        except pygame.error as error:
            print("Audio disabled:", error)
            self.channels = []

    def volume(self):
        # HALFVOLS shifts the two volume nibbles right twice in demo mode.
        gain_fx = self.bed * (0.25 if self.demo else 1.0)
        for ch, gain in zip(
            self.channels, (0.88 * gain_fx, 0.80 * gain_fx, 0.72 * gain_fx, 0.95)
        ):
            ch.set_volume(0 if self.muted else gain)

    def toggle(self):
        self.muted = not self.muted
        self.volume()

    def pause(self, value):
        self.paused = value
        for ch in self.channels:
            ch.pause() if value else ch.unpause()

    def stop_effects(self):
        for ch in self.channels[:3]:
            ch.stop()

    def stop(self):
        self.stop_effects()
        self.words.clear()
        self.bed = 1.0
        self.volume()
        self.delay = 0
        if self.channels:
            self.channels[3].stop()

    def effect(self, name):
        if not self.channels or not self.effects or self.paused:
            return
        lane = LANES[name]
        if lane == 2:
            self.stop_effects()
        if (
            name == "dive"
            and self.channels[1].get_busy()
            and self.channels[1].get_sound() is self.clips["laser_shot"]
        ):
            return
        self.channels[lane].play(self.clips[name], loops=-1 if name in LOOPS else 0)

    def say(self, *addresses, delay=0):
        if not self.channels or not self.speech:
            return
        self.channels[3].stop()
        self.words = deque(addresses)
        self.delay = delay
        if not delay:
            self.tick()

    def tick(self):
        if self.paused or not self.channels:
            return
        # Keep the SC-01 audible over the longer two-chip explosions.
        # Gain changes use the same 60 Hz clock as the speech queue.
        target = (
            0.32
            if self.channels[3].get_busy() or (self.words and self.delay <= 4)
            else 1.0
        )
        if self.bed != target:
            self.bed += max(-0.17, min(0.04, target - self.bed))
            self.volume()
        if self.delay:
            self.delay -= 1
            if self.delay:
                return
        voice = self.channels[3]
        if self.words and not voice.get_busy():
            voice.play(self.clips[f"voice_{self.words.popleft():04x}"])
        if self.words and voice.get_queue() is None:
            voice.queue(self.clips[f"voice_{self.words.popleft():04x}"])

    def attract(self):
        if self.channels and not self.delay and not self.channels[3].get_busy():
            self.effect("goyak_fx")
            self.say(self.rng.choice((0x115D, 0x116D, 0x11C7, 0x115D)), delay=59)

    def coin(self):
        self.effect("cnsd")
        self.say(self.rng.choice((0xB3BE, 0x11C7)), delay=14)

    def select(self, table, rank, delay=0):
        # UNEQRND rejects an immediate repeat from the same table.
        address = self.rng.choice([a for a in table if a != self.last.get(table)])
        self.last[table] = address
        suffix = rank_words(rank) if address in PREFIXES else ()
        self.say(address, *suffix, delay=delay)

    def lost(self, rank, last):
        self.effect("player_explosion")
        if last:
            self.say(
                self.rng.choice((0x1243, 0x12CE)),
                *rank_words(rank),
                self.rng.choice(FOLLOW),
                delay=24,
            )
        else:
            self.select(LOSS, rank, 24)

    def finale(self, rank):
        # $AFCE is a pointer table. $B0B0 chooses one of four leads.
        self.effect("ship_explosion")
        promotion = (0x1298,) if rank < 5 else ()
        lead = self.rng.choice((0x1237, 0xA985, 0xA9A8, 0xA9C1))
        self.say(lead, *promotion, *rank_words(rank + 1), delay=38)

    def enter(self, mission, building=False):
        self.stop_effects()
        if mission == 1:
            self.effect("large_invader" if building else "invader_thump")
        elif mission == 4:
            self.effect("star_spiral")
        elif mission == 5:
            self.effect("black_hole")
            self.effect("background_ship")
