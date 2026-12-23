"""Native equivalents of the Astro action lists at $85E0..$872D."""


def bounce(direction):
    # $1DAC integrates acceleration before velocity. Start each half with fresh velocity.
    for start, image in ((0, 0x2281), (384, 0x22CE)):
        for t in range(1, 12):
            yield direction * 384, start - 32 * t, image


def robot(path):
    if path in (0x8649, 0x864F):
        for _ in range(5):
            yield from bounce(-1)
        if path == 0x8649:
            for _ in range(3):
                yield from bounce(1)
            for _ in range(3):
                yield from bounce(-1)
    elif path == 0x8653:
        for _ in range(5):
            yield from bounce(1)
    elif path in (0x86D2, 0x86E8):
        for _ in range(180):
            yield (256 if path == 0x86D2 else -256), 0, 0x808D
    else:
        sign = 1 if path == 0x8662 else -1
        speed = sign * 512
        for count, accel in [(32, 0), (64, -8), (24, 0), (64, -8), (63, 0)]:
            for _ in range(count):
                speed += sign * accel
                yield speed, 0, 0x80B3


# $86FE, indexed by the low nibble of R at $8741.
PATHS = (
    0x86D2,
    0x86D2,
    0x86E8,
    0x86E8,
    0x8662,
    0x8662,
    0x869A,
    0x86E8,
    0x864F,
    0x8653,
    0x869A,
    0x86D2,
    0x864F,
    0x8653,
    0x86D2,
    0x86E8,
)


class Flight:
    def __init__(self, path):
        self.side = {0x8649: 176, 0x864F: 176, 0x8653: 0, 0x86E8: 180, 0x869A: 180}.get(
            path, 0
        ) * 256
        self.depth = (
            0x4100
            if path in (0x86D2, 0x86E8)
            else 0x4280 if path in (0x8662, 0x869A) else 0x4200
        )
        self.points = (
            300
            if path in (0x864F, 0x8653)
            else 100 if path in (0x86D2, 0x86E8) else 200
        )
        self.steps = robot(path)
        self.image = None

    def step(self):
        step = next(self.steps, None)
        if step is None:
            return False
        ds, dd, self.image = step
        self.side += ds
        self.depth += dd
        return 0 <= self.side < 0xBA00
