"""$2BB9–$2Dxx. Each ray draws outwards twice, erasing itself on pass two."""

# $0AE8. The reversed table gives the other component.
COS = tuple(bytes.fromhex("""
ff ff ff ff fe fd fc fb fa f8 f7 f5 f3 f1 ef ed
ea e7 e5 e2 df dc d8 d5 d1 ce ca c6 c2 be b9 b5
b1 ac a7 a2 9d 98 93 8e 89 84 7e 79 73 6d 68 62
5c 56 50 4a 44 3e 38 32 2c 26 1f 19 13 0d 06 00
"""))


class Ray:
    def __init__(self, q, i, outer):
        d, s = COS[i], COS[63 - i]
        d0, s0 = d * 16 >> 8, s * 16 >> 8
        d1, s1 = d * outer >> 8, s * outer >> 8
        down = q & 2
        left = q in (1, 2)
        # Clip both coordinates along the line before dividing into steps.
        edge = 200 if down else 92
        if d1 > edge:
            s1 -= (s1 - s0) * (d1 - edge) // (d1 - d0)
            d1 = edge
        edge = 100 if left else 92
        if s1 > edge:
            d1 -= (d1 - d0) * (s1 - edge) // (s1 - s0)
            s1 = edge
        dd, ds = d1 - d0, s1 - s0
        self.length = max(dd, ds)
        sign_d = -1 if down else 1
        sign_s = -1 if left else 1
        self.depth = 0x3200 + sign_d * d0 * 64
        self.side = 0x6400 + sign_s * s0 * 256
        self.vd = sign_d * (dd * 64 // self.length)
        self.vx = sign_s * (ds * 256 // self.length)
        self.age = 0

    def step(self, pixels):
        step = self.age % self.length + 1
        x = (self.side + step * self.vx) >> 8
        y = 319 - ((self.depth + step * self.vd) >> 6)
        point = x, y
        if point in pixels:
            pixels.remove(point)
        else:
            pixels.add(point)
        self.age += 1
        return self.age < 2 * self.length


class Rays:
    def __init__(self):
        self.pixels = set()
        self.slots = [None] * 32

    def update(self, age, rng):
        # Approximate foreground work with half a table per frame.
        if age < 40:
            return
        for i in range(age % 2, 32, 2):
            ray = self.slots[i]
            if ray is None:
                if 48 <= age < 160:
                    continue
                ray = Ray(rng.randrange(4), rng.randrange(64), 56 if age < 48 else 255)
            self.slots[i] = ray if ray.step(self.pixels) else None
