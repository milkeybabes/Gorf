"""Space Warp vectors. Depth has six fractional bits, side has eight."""

from dataclasses import dataclass
from laser_flight import course

# $A221. Initial depth and side offsets, then rotation and growth shifts.
PROFILES = (
    (-417, 793, 6, 0, 4, 6),
    (-404, 825, 6, 8, 4, 6),
    (14, -770, 6, 8, 4, 6),
    (9, -833, 6, 0, 4, 6),
    (-225, 1135, 6, 0, 2, 6),
    (-326, 1661, 7, 0, 3, 6),
    (-299, -1019, 6, 0, 1, 6),
    (-118, 1697, 7, 8, 3, 6),
)

# $A1F7 and the three action lists it selects. The last pose holds until exit.
FIGHTER = ((0x9E7F, 120), (0x9E6F, 110), (0x9E5B, 90), (0x9E38, 0))
SAUCER = ((0x9EC5, 110), (0x9EDA, 90), (0x9ECA, 80), (0x9EA8, 70), (0x9E85, 0))
ROBOT = ((0x233E, 90), (0x231B, 80), (0x2346, 60), (0x2363, 50), (0x2281, 0))
MISSILE = (
    (0x9EE6, 10),
    (0x9EEB, 12),
    (0x9EF1, 16),
    (0x9EFD, 24),
    (0x9F0B, 32),
    (0x9F28, 16),
)


def pose(sequence, age):
    for image, duration in sequence:
        if age < duration or not duration:
            return image
        age -= duration


class Attacker:
    def __init__(self, profile, mirror, sequence):
        self.d, self.s, self.turn_d, self.grow_d, self.turn_s, self.grow_s = PROFILES[
            profile
        ]
        self.mirror = mirror
        self.sequence = sequence
        self.age = -1
        self.depth = 0x3200
        self.side = 0x6400

    @property
    def image(self):
        return pose(self.sequence, self.age) if self.age >= 0 else None

    def step(self, speed):
        # $A0B0. The sideways rotation uses the depth before growth.
        for _ in range(speed):
            d = self.d - (self.s >> self.turn_d)
            self.d = d + (d >> self.grow_d if self.grow_d else 0)
            self.depth = 0x3200 + self.d
            if not 0 <= self.depth < 0x4A00:
                return False
            s = self.s + (d >> self.turn_s)
            self.s = s + (s >> self.grow_s)
            self.side = 0x6400 + (-self.s if self.mirror else self.s)
            if not 0 <= self.side < 0xB000:
                return False
        self.age += 1
        return True


@dataclass
class Missile:
    depth: int
    vd: int
    side: int
    vx: int
    age: int = 0

    @classmethod
    def aim(cls, ship, player):
        # $A2B6. Both axes arrive together even with integer velocities.
        distance = abs((ship.depth >> 8) - (player.depth >> 8))
        ticks = 48 - 7 * min(player.hardness, 5) + distance // 2
        return cls(
            *course(ship.depth, player.depth, ticks),
            *course(ship.side, player.side, ticks)
        )

    @property
    def image(self):
        return pose(MISSILE, self.age)

    @property
    def mirror(self):
        return 22 <= self.age < 38 and bool((self.age - 22) & 4)

    def step(self):
        self.age += 1
        self.depth += self.vd
        self.side += self.vx
        return 0 <= self.depth < 0x5000 and 0 <= self.side < 0xBA00 and self.age < 110
