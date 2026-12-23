"""Flag Ship motion and destructible picture, $AB8F–$AFCC."""

from dataclasses import dataclass


def pixels(byte):
    for i in range(4):
        pen = (byte >> (6 - 2 * i)) & 3
        if pen:
            yield i, pen


class Hull:
    def __init__(self, rom):
        # $AB8F copies the picture to writable RAM at $DDB0.
        self.data = bytearray(rom.read_bytes(0xA6C1, 384))
        self.depth = 0x4000
        self.side = 0x1000
        self.vd = -2
        self.vx = 64
        self.ticks = 0

    @property
    def right(self):
        return self.ticks % 384 < 192

    @property
    def x(self):
        return self.side >> 8

    @property
    def bottom(self):
        return 320 - (self.depth >> 6)

    def step(self):
        # $AC0D, $1DAC. Four 96-tick acceleration segments per round trip.
        self.vx += (2, -2, -2, 2)[self.ticks // 96 % 4]
        self.side += self.vx
        self.depth += self.vd
        self.ticks += 1
        if self.ticks % 192 == 0:
            self.vx = 64 if self.right else -64
        if self.ticks % 2304 == 0:
            self.vd = -self.vd

    def index(self, column, row):
        return 6 * (63 - column if self.right else column) + row

    def picture(self):
        for i, byte in enumerate(self.data):
            if byte:
                col, row = divmod(i, 6)
                x = self.x + (63 - col if self.right else col)
                for offset, pen in pixels(byte):
                    yield x, self.bottom - 1 - row * 4 - offset, pen

    def detach(self, start, row, drift):
        # $AE17 copies three adjacent bytes across, clearing each as it goes.
        dots = []
        for i in range(3):
            addr = self.index(start + i, row)
            dots.extend((i, -1 - j, pen) for j, pen in pixels(self.data[addr]))
            self.data[addr] = 0
        if dots:
            return Fragment(
                self.side + (start << 8),
                self.depth + (row << 8),
                self.vx + 8 * (start - 32),
                self.vd + drift,
                dots,
            )

    def strike(self, column):
        # $AEF8 scans from the underside. Only the first occupied byte counts.
        if not 0 <= column < 64:
            return None, False
        for row in range(6):
            addr = self.index(column, row)
            byte = self.data[addr]
            if byte:
                core = (
                    28 <= addr // 6 < 42
                    and row in (2, 3)
                    and any(p == 3 for _, p in pixels(byte))
                )
                return self.detach(max(0, min(61, column - 1)), row, -128), core
        return None, False


@dataclass
class Fragment:
    side: int
    depth: int
    vx: int
    vd: int
    dots: list
    age: int = 0

    def step(self):
        self.age += 1
        self.side += self.vx
        self.depth += self.vd
        return self.age < 112 and 0 <= self.depth < 0x5000 and 0 <= self.side < 0xB600

    def picture(self):
        for x, y, p in self.dots:
            yield (self.side >> 8) + x, 320 - (self.depth >> 6) + y, p


class Fireball:
    # $A915. The first picture is a narrow strip. $A841 is the impact spark.
    stages = (
        (5, 0x2401),
        (11, 0xA84D),
        (23, 0xA858),
        (29, 0xA869),
        (47, 0xA880),
        (143, 0xA89D),
    )

    def __init__(self, hull, player):
        self.side = hull.side + 0x2000
        self.depth = hull.depth - 256
        self.age = 0
        self.vd = -251
        # $A8C0 uses half-resolution coordinates, with an offset on the muzzle.
        rng = player.rng
        target = rng.randrange(128) if rng.randrange(8) < 3 else player.side >> 9
        # ADD A,C wraps an eight-bit offset. Its carry feeds SBC HL,BC.
        muzzle = (self.side >> 9) + ((rng.randrange(32) - 15) & 255)
        self.vx = 6 * (target - (muzzle & 255) - (muzzle >> 8))
        self.gravity = -2 * min(player.hardness, 4)

    @property
    def image(self):
        return next(a for end, a in self.stages if self.age < end)

    @property
    def mirror(self):
        return self.age >= 11 and ((self.age - 11) // 3) % 2 == 1

    def step(self):
        self.age += 1
        self.vd += 3 if self.age <= 29 else self.gravity
        self.depth += self.vd
        self.side += self.vx
        if self.age in (5, 11, 23, 29, 47):
            self.side -= 256
        return self.age < 143 and 0 <= self.depth < 0x5000 and 0 <= self.side < 0xB600


class Escort:
    """$B233. Later ranks have a robot at each end of the ship."""

    def __init__(self, offset):
        self.offset = offset
        self.attached = True
        self.age = 0
        self.side = self.depth = 0
        self.vx = 0

    def release(self, direction):
        self.direction = direction
        self.vx = direction * 128
        self.vd = 64
        self.attached = False

    def step(self, hull):
        if self.attached:
            self.side = hull.side + (self.offset << 8)
            self.depth = hull.depth + 0x600
        else:
            # The turning arc at $3AFF / $3B5A leads into a dive.
            self.age += 1
            self.vd -= 3 if self.age <= 52 else 0
            if self.age <= 24:
                self.vx += self.direction * 2
            elif self.age <= 52:
                self.vx -= self.direction * 4
            else:
                self.vx -= self.direction
            self.side += self.vx
            self.depth += self.vd
        return 0 <= self.side < 0xB600 and 0 <= self.depth < 0x5000
