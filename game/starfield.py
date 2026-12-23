"""Star positions reset each raster. The intensity stream runs continuously."""

from video import STARS, phase, intensity, GREY


class Starfield:
    def __init__(self):
        self.frame = 0

    def update(self):
        self.frame += 1

    def render(self, surface):
        base = phase(self.frame)
        for x, y in STARS:
            surface.set_at((x, y), GREY[intensity(base, x, y)])
