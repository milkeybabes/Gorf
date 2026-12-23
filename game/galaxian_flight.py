"""Galaxian rack slots and attack vectors. Addresses refer to the supplied parent set."""

from dataclasses import dataclass
from laser_flight import CURL, TURN

# $9BA8. Bit zero is unused. A slot number keeps its column even in flight.
MASKS = (6, 14, 30, 14, 14, 30, 14, 6)
# $94D9, $9891. Tables indexed by the low three bits of a slot number.
WINGS = {
    1: (0x91FF, 0x9217),
    2: (0x922F, 0x9247),
    3: (0x925F, 0x9277),
    4: (0x928F, 0x928F),
}
POSES = {
    1: (0x91FF, 0x93C4, 0x93EA, 0x9410, 0x9433),
    2: (0x922F, 0x933B, 0x9361, 0x9387, 0x93AA),
    3: (0x925F, 0x92B2, 0x92D8, 0x92FE, 0x9321),
    4: (0x928F, 0x944D, 0x9470, 0x9493, 0x94B6),
}
# $9A00–$9A37. Each record has a launch gate and up to three (slot, offset) pairs.
GROUPS = (
    (12, -1, ((11, -16), (19, 0), (20, 0))),
    (20, 1, ((19, 0), (27, 16), (20, 0))),
    (36, -1, ((35, -16), (43, 0), (44, 0))),
    (44, 1, ((43, 0), (51, 16), (44, 0))),
)
# $98F8, $991F, $9944, $99C2. Times measured from the end of the roll.
RETARGET = {1: (0, 38), 2: (0, 46), 3: (0, 48, 88), 4: (0, 38, 88)}
END = {1: 148, 2: 158, 3: 168, 4: 168}
GORF = (0x2281, 0x22CE)


@dataclass
class Alien:
    slot: int
    mode: str = "waiting"
    alive: bool = True
    age: int = 0
    side: int = 0
    depth: int = 0
    mirror: bool = False
    pose: int = 0
    offset: int = 0
    free: bool = False

    @property
    def row(self):
        return self.slot & 7

    @property
    def column(self):
        return self.slot >> 3

    @property
    def home_depth(self):
        return 0x3000 + self.row * 0x400

    @property
    def visible(self):
        return self.alive and self.mode not in ("waiting", "hidden")

    @property
    def image(self):
        if self.mode == "rack":
            return WINGS[self.row][(self.side >> 9) & 1]
        if self.mode == "robot":
            return GORF[(self.age // 5) & 1]
        return POSES[self.row][self.pose]

    def settle(self, x):
        self.mode = "rack"
        self.depth = self.home_depth
        self.side = x << 8
        self.mirror = False
        self.pose = 0

    def enter(self):
        # $3B43 / $310A. The same routine brings back an unsuccessful diver.
        self.mode = "entry"
        self.depth = 0x4800
        self.age = 0
        self.free = False

    def launch(self, sign, offset=0):
        self.age = 0
        self.mode = "attack"
        self.offset = offset
        self.sign = sign
        self.vx = 128 * sign
        self.vd = 64
        self.ad = -3
        self.ax = 2 * sign

    def aim(self, game):
        # $9838 compensates for the escort's displacement before steering.
        own = ((self.side >> 8) - self.offset) & 255
        desired = ((game.side >> 10) - (own >> 2)) >> 2
        speed = self.vx >> 8
        self.ax = desired - speed
        if (desired < 0) != (speed < 0):
            self.ax += self.ax >> 1
        self.pose = min(3, abs(self.ax) // 2)

    def leave(self, game):
        self.mode = "hidden"
        self.age = 0
        if game.player_alive and (
            self.free or game.enemies_left < min(24, 4 * game.hardness)
        ):
            self.free = True
        elif game.player_alive and self.row == 4 and game.rng.randrange(4) == 0:
            self.mode = "robot"
            self.side = game.home(self) << 8
            self.depth = self.home_depth
            self.sign = game.rng.choice((-1, 1))
            self.mirror = False
        else:
            self.free = False

    def step(self, game):
        if self.mode in ("waiting", "rack"):
            return
        if self.mode == "hidden":
            self.age += 1
            if self.age < 3:
                return
            if not self.free or not game.player_alive:
                self.enter()
                return
            # $3BE3 / $98D0. In free flight each pass starts over the playfield.
            self.mode = "attack"
            self.side = (32 + game.rng.randrange(128)) << 8
            self.depth = 0x4800
            self.vx = self.ax = self.ad = 0
            self.vd = -73 - 4 * min(10, game.hardness)
            self.age = 0
        if self.mode == "robot":
            # $9987. The command ship can return as a flapping Gorf.
            if self.age < 100:
                self.side += self.sign * 256
            else:
                self.depth += 64
            self.age += 1
            if self.age >= 117 or not 0 <= self.side < 182 * 256:
                self.enter()
            return
        if self.mode == "entry":
            self.side = game.home(self) << 8
            self.depth -= 128
            self.pose = TURN[min(8, self.age // 2)]
            self.mirror = self.age < 10
            self.age += 1
            if self.depth <= self.home_depth:
                self.settle(game.home(self))
            return
        t = self.age
        if self.free:
            if t in range(12, 97, 12):
                self.offset = 0
                self.aim(game)
                if game.skill_factor or game.rng.randrange(2):
                    game.fire_enemy(self)
            if t >= 48 and game.hardness:
                self.ad = -1
        elif t < 52:
            self.pose = CURL[t]
            self.mirror = (self.sign > 0) ^ (28 <= t < 44)
            if t == 24:
                self.ax = -4 * self.sign
        else:
            t -= 52
            self.ad = 0
            if t in RETARGET[self.row]:
                self.aim(game)
            if t in (0, 18) or (self.row == 2 and t == 46):
                game.fire_enemy(self)
        self.vx += self.ax
        self.vd += self.ad
        self.side += self.vx
        self.depth += self.vd
        self.age += 1
        if (
            not 0 <= self.side < 182 * 256
            or not 0 <= self.depth < 0x5000
            or self.age >= (174 if self.free else 52 + END[self.row])
        ):
            self.leave(game)
