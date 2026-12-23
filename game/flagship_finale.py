"""Flag Ship breakup and palette sweep, $AFD6–$B10E."""

from video import rgb
from warp_rays import COS


class Finale:
    def __init__(self, hull):
        self.age = 0
        self.x = hull.x + 32
        self.y = hull.bottom - 11
        self.rays = []
        self.pixels = set()
        self.pieces = [
            (i, j)
            for j in range(6)
            for i in range(0, 62, 3)
            if any(hull.data[hull.index(i + k, j)] for k in range(3))
        ]
        self.pieces.sort(key=lambda p: abs(p[0] - 31) + abs(p[1] - 2) * 4, reverse=True)

    @property
    def colour(self):
        # The foreground palette loop has variable latency on the board.
        if self.age < 8 or self.age >= 436:
            return None
        if self.age < 12:
            return rgb(4)
        return rgb((self.age - 12) * 112 // 424)

    def step(self, m):
        self.age += 1
        # $AFA7 calls the same three-byte cutter with row-dependent velocity.
        if self.age % 3 == 0 and self.pieces:
            i, j = self.pieces.pop()
            piece = m.hull.detach(i, j, (-128, -64, -16, 16, 64, 127)[j])
            if piece:
                m.fragments.append(piece)
        if self.age < 9:
            return
        # $2D8B keeps the rays growing. Each slot begins at radius six.
        if self.age % 3 == 0 and len(self.rays) < 96:
            i = m.rng.randrange(64)
            dx = COS[i] * m.rng.choice((-1, 1))
            dy = COS[63 - i] * m.rng.choice((-1, 1))
            self.rays.append((dx, dy, self.age))
        for dx, dy, born in self.rays:
            radius = 6 + (self.age - born) // 3
            if (self.age - born) % 3 or radius > 255:
                continue
            x = self.x + (radius * dx >> 8)
            y = self.y + (radius * dy >> 8)
            if 0 <= x < 192 and 27 <= y < 319:
                self.pixels.add((x, y))
