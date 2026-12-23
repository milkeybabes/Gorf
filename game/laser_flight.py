"""Laser Attack vectors. One depth unit is 1/64 pixel, one side unit is 1/256."""

from dataclasses import dataclass

# $8CAC. Three fighters in a row, Gorf above, laser below.
OFFSETS = ((0, 4), (16, 4), (32, 4), (16, 8), (16, 0))
BUG = (0x8AFA, 0x8B12, 0x8B32, 0x8B52, 0x8B72)
GORF, GUN = 0x2346, 0x8AD7
TURN = (0, 1, 2, 3, 4, 3, 2, 1, 0)
CURL = (
    (0,) * 8
    + (1,) * 4
    + (2,) * 4
    + (3,) * 4
    + (4,) * 8
    + (3,) * 4
    + (2,) * 4
    + (1,) * 4
    + (0,) * 12
)


def course(start, target, ticks):
    # $1F20. The integer quotient gives speed. Apply the remainder up front.
    speed = abs(target - start) // ticks
    if target < start:
        speed = -speed
    return target - speed * ticks, speed


@dataclass
class Anchor:
    team: int
    side: int
    wait: int
    depth: int = 0x2800
    firing: bool = False
    vx: int = 0
    vd: int = 0

    def fly(self, game):
        # $8EE4. With three or fewer survivors the two ranges merge.
        r = game.rng.randrange
        base, spread = ((64, 48), (32, 24), (32, 24), (16, 16))[min(3, game.hardness)]
        self.wait = base + r(spread)
        depth = 0x1800 + r(0x2000)
        sparse = game.enemies_left < 4
        side = 0x200 + r(0x8C00) if sparse else (0x200, 0x4800)[self.team] + r(0x4800)
        aim = (game.side >> 8) - 9
        if r(2 if sparse else 4) == 0 and 0 <= aim < 178:
            side = aim << 8
        self.side, self.vx = course(self.side, side, self.wait)
        self.depth, self.vd = course(self.depth, depth, self.wait)

    def move(self):
        self.side += self.vx
        self.depth += self.vd
        if self.side < 0 or self.side >= 0x9C00:
            self.side = max(0, min(0x9C00, self.side))
            self.vx = 0
        if not 0x1800 <= self.depth < 0x3800:
            self.depth = max(0x1800, min(0x3800, self.depth))
            self.vd = 0


@dataclass
class Member:
    home: Anchor
    slot: int
    alive: bool = True
    mode: str = "attached"
    pose: int = 0
    mirror: bool = False
    age: int = 0

    def __post_init__(self):
        self.attach()

    @property
    def image(self):
        if self.slot == 4:
            return GUN
        if self.slot == 3:
            return GORF
        return BUG[self.pose]

    def position(self):
        x, d = OFFSETS[self.slot]
        return self.home.side + (x << 8), self.home.depth + (d << 8)

    def attach(self):
        self.side, self.depth = self.position()
        self.mode = "attached"
        self.pose = 0
        self.mirror = False

    def launch(self, sign):
        # $3C42 / $3C48 select mirrored versions of the same turn.
        self.mode = "dive"
        self.age = 0
        self.sign = sign
        self.vx, self.vd = sign * 128, 64
        self.ax, self.ad = sign * 2, -3

    def target(self, side):
        # $3A71 works in four-pixel cells and uses the signed high byte.
        desired = ((side >> 10) - (self.side >> 10)) >> 2
        velocity = self.vx >> 8
        self.ax = desired - velocity
        if (velocity < 0) != (desired < 0):
            self.ax *= 2
        self.pose = min(3, abs(self.ax) // 2)
        self.mirror = self.ax > 0

    def reenter(self, game):
        self.depth = 0x4800
        self.age = 0
        if (game.player_alive or game.death_age < 144) and (
            self.mode == "free" or game.enemies_left < min(24, game.hardness * 4)
        ):
            self.mode = "free"
            # $3BE3. A small force can keep attacking from the top.
            self.side = (32 + game.rng.randrange(128)) << 8
            self.vd = -73 - 4 * min(10, game.hardness)
            self.vx = self.ad = 0
            self.age = 52
        else:
            self.mode = "return"
            # $3C0D uses the empty pattern $2406 during the change of routine.
            self.age = -12

    def step(self, game):
        if self.mode == "attached":
            self.attach()
        elif self.mode == "return":
            # $3A06. Track the moving slot until the two depths meet.
            if self.age < 0:
                self.age += 1
                return
            self.side, d = self.position()
            self.depth -= 128
            self.pose = TURN[min(self.age // 2, len(TURN) - 1)]
            self.age += 1
            if self.depth <= d:
                self.attach()
        else:
            t = self.age
            if t < 52:
                self.pose = CURL[t]
                self.mirror = (self.sign > 0) ^ (28 <= t < 44)
                if t == 24:
                    self.ax = -4 * self.sign
            elif (t - 52) % 20 == 0:
                self.ad = -int(t > 52 and game.hardness > 0)
                self.target(game.side)
            # $1DAC updates velocity before position.
            self.vx += self.ax
            self.vd += self.ad
            self.side += self.vx
            self.depth += self.vd
            self.age += 1
            if (
                not (0 <= self.side < 182 * 256 and 0 <= self.depth < 0x5000)
                or self.age >= 372
            ):
                self.reenter(game)
