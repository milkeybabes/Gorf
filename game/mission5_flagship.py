"""Mission five. The same mutable picture drives rendering and damage."""

import random
from flagship_flight import Hull, Fireball, Escort
from flagship_finale import Finale
from mission2_laser import BURST, DEATH, SHIP, Burst
from player import FireBase
from sprites import decode_2bpp_sprite, render_rom_text
from video import SPACE, rgb, phase, intensity

SPARK = tuple(rgb(0x54, i) for i in range(16))
ROBOT = 0x2346


class Barrier:
    def __init__(self):
        # $37B5 called with +2 at $B19A, then shifted by twelve video bytes.
        self.height = [0] * 192
        level = 0x6400
        for i in range(97):
            level += 2 * (i + 1)
            self.height[96 - i] = self.height[95 + i] = level >> 8

    def hit(self, bolt):
        # $3806 looks ahead three columns, then removes five.
        x = bolt.x
        h = next((v for v in self.height[x : x + 3] if v), 0)
        depth = (314 - bolt.y) // 4
        if h and 0 <= 12 + (h >> 2) - depth + 4 < 7:
            for i in range(max(0, x - 1), min(192, x + 4)):
                self.height[i] = 0
            return True
        return False


class FlagShipMission(FireBase):
    max_depth = 0x1F00
    death_wait = 144
    ready = True

    def __init__(self, rom, skill_factor=0, sfx=None):
        self.sfx = sfx
        self.rng = random.Random()
        self.skill_factor = self.hardness = skill_factor
        self.age = self.play_ticks = 0
        self.hull = Hull(rom)
        self.shield = Barrier()
        self.shots = []
        self.fragments = []
        self.explosions = []
        self.escorts = [Escort(i) for i in (0, 54)] if skill_factor else []
        self.final = None
        self.dots = {}
        for addr in (
            SHIP,
            *BURST,
            *DEATH,
            ROBOT,
            0xA841,
            *(addr for _, addr in Fireball.stages),
        ):
            image = decode_2bpp_sprite(rom, addr)
            for flip in (False, True):
                self.dots[addr, flip] = [
                    (image.width - 1 - x if flip else x, y - image.height, p)
                    for y, line in enumerate(image.pixels)
                    for x, p in enumerate(line)
                    if p
                ]
        self.scores = {
            n: render_rom_text(rom, str(n), SPACE, 1, spacing=0) for n in (150, 100)
        }
        self.spawn()

    def spawn(self):
        super().spawn()
        self.death_age = 0
        self.shots.clear()
        self.fragments.clear()
        self.fire_wait = 20

    @property
    def enemies_left(self):
        return int(self.final is None)

    def fire_quark_laser(self):
        if not self.final:
            super().fire_quark_laser()

    def sprite(self, addr, x, bottom, flip=False):
        for dx, dy, p in self.dots[addr, flip]:
            yield x + dx, bottom + dy, p

    def picture(self, obj):
        if isinstance(obj, Fireball):
            return self.sprite(
                obj.image, obj.side >> 8, 320 - (obj.depth >> 6), obj.mirror
            )
        if isinstance(obj, Escort):
            return self.sprite(ROBOT, obj.side >> 8, 320 - (obj.depth >> 6))
        return obj.picture()

    def attack(self):
        # $ADBF alternates fireball and escort opportunities on higher ranks.
        self.fire_wait -= 1
        if self.fire_wait > 0:
            return
        if self.escorts and self.rng.randrange(2):
            e = self.rng.choice(self.escorts)
            if e.attached and 32 <= e.side >> 8 < 176:
                self.sound("dive")
                e.release(self.rng.choice((-1, 1)))
                self.fire_wait = 24 + self.rng.randrange(32)
                return
        self.sound("fireball")
        self.shots.append(Fireball(self.hull, self))
        base, mask = ((40, 63), (32, 31), (28, 15), (16, 15), (12, 15), (8, 15))[
            min(5, self.hardness)
        ]
        self.fire_wait = base + self.rng.randrange(mask + 1)

    def laser_hit(self):
        bolt = self.laser
        if not bolt:
            return 0
        bolt.y -= 4
        if bolt.y <= 26:
            self.laser = None
            return 0

        def touches(picture):
            return any(
                x == bolt.x and bolt.y - 6 <= y < bolt.y + 6 for x, y, _ in picture
            )

        # $AC8D tests the ship, the barrier, then objects in groups 1 and 8.
        if bolt.y - 6 < self.hull.bottom and touches(self.hull.picture()):
            piece, core = self.hull.strike(bolt.x - self.hull.x)
            if piece:
                self.fragments.append(piece)
                self.laser = None
                if not core:
                    self.sound("ship_shotoff")
                if core:
                    self.final = Finale(self.hull)
                    self.escorts.clear()
                return 20
        if self.shield.hit(bolt):
            self.laser = None
        else:
            for group, points in ((self.fragments, 150), (self.escorts, 100)):
                for obj in group:
                    if touches(self.picture(obj)):
                        group.remove(obj)
                        self.explosions.append(Burst((bolt.x, bolt.y), points))
                        self.laser = None
                        return points
        return 0

    def contact(self):
        ship = {
            (x, y)
            for x, y, _ in self.sprite(SHIP, self.player_x - 6, self.player_y + 8)
        }
        for group in (self.shots, self.fragments, self.escorts):
            for obj in group:
                if any((x, y) in ship for x, y, _ in self.picture(obj)):
                    group.remove(obj)
                    self.player_alive = False
                    self.laser = None
                    return True
        return False

    def update(self, move_dx, move_dy):
        self.age += 1
        points = 0
        hit = cleared = False
        for e in self.explosions:
            e.age += 1
        self.explosions = [e for e in self.explosions if e.age < 53]
        self.shots = [s for s in self.shots if s.step()]
        self.fragments = [p for p in self.fragments if p.step()]
        if self.final:
            self.final.step(self)
            if self.final.age == 8:
                if self.sfx:
                    self.sfx.finale(self.skill_factor)
                points = 1000
            cleared = self.final.age >= 820
        elif not self.player_alive:
            self.death_age += 1
        else:
            self.move(move_dx, move_dy)
            self.play_ticks += 1
            if self.play_ticks >= 1200 and (self.play_ticks - 1200) % 1025 == 0:
                self.hardness += 1
            self.hull.step()
            self.escorts = [e for e in self.escorts if e.step(self.hull)]
            self.attack()
            points = self.laser_hit()
            if not self.final:
                hit = self.contact()
        return dict(points=points, player_hit=hit, cleared=cleared)

    def render(self, surface):
        base = phase(self.age)

        def draw(dots):
            for x, y, p in dots:
                if 0 <= x < 192 and 0 <= y < 320:
                    surface.set_at(
                        (x, y), SPARK[intensity(base, x, y)] if p == 3 else SPACE[p]
                    )

        if self.final and self.final.colour is not None:
            surface.fill(self.final.colour)
        if not self.final or self.final.age < 8:
            draw(
                (x, y, 3)
                for x, h in enumerate(self.shield.height)
                if h
                for y in range(268 - h, 272 - h)
            )
        if not self.final or self.final.age < 235:
            draw(self.hull.picture())
        for obj in (*self.escorts, *self.fragments, *self.shots):
            draw(self.picture(obj))
        if self.final:
            draw((x, y, 3) for x, y in self.final.pixels)
        if self.laser:
            surface.fill(SPACE[1], (self.laser.x, self.laser.y - 6, 1, 12))
        for e in self.explosions:
            if e.age < 25:
                draw(self.sprite(BURST[e.age // 5], e.center[0] - 8, e.center[1] + 8))
            else:
                img = self.scores[e.points]
                surface.blit(img, img.get_rect(center=e.center))
        if self.player_alive:
            draw(self.sprite(SHIP, self.player_x - 6, self.player_y + 8))
        elif self.death_age < 80:
            draw(
                self.sprite(
                    DEATH[self.death_age // 16],
                    self.player_x - 8,
                    self.player_y + 8,
                    bool(self.death_age & 8),
                )
            )
