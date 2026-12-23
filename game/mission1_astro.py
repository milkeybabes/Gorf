"""Astro Battles. See docs/FIDELITY.md for timing limits."""

from dataclasses import dataclass
import random
import pygame
from video import ink, phase, rgb, SKY, GROUND, LAND
from sprites import decode_2bpp_sprite
from player import FireBase, LaserBolt
from flights import Flight, PATHS

LOGICAL_W, LOGICAL_H = 204, 320


@dataclass
class Explosion:
    x: int
    y: int
    timer: int = 0
    max_timer: int = 16


@dataclass
class Bomb:
    x: int
    y: int
    phase: int
    age: int = 0


class Field:
    def __init__(self):
        # $37B5. The two write pointers start at 95 and 96.
        self.height = [0] * 192
        delta, level = 0, 0x6400
        for i in range(97):
            delta -= 2
            level += delta
            # HL starts at $DD39 and decrements, DE at $DD38 increments.
            # The second write overwrites the first pair.
            self.height[96 - i] = self.height[95 + i] = level >> 8
        self.timer = 0

    def hit(self, b):
        if self.timer:
            return False
        # $3806 searches three lines and clears five.
        h = next((v for v in self.height[b.x : b.x + 3] if v), 0)
        if h and 0 <= (h >> 2) - ((312 - b.y) // 4) + 4 < 7:
            for x in range(max(0, b.x - 1), min(192, b.x + 4)):
                self.height[x] = 0
            return True
        return False


class AstroBattlesMission(FireBase):
    def __init__(self, rom, skill_factor=0, sfx=None):
        self.skill_factor = skill_factor
        self.sfx = sfx
        self.spawn()
        self.rng = random.Random()
        self.surfaces = {}
        self.masks = {}
        self.dots = {}

        for addr in [
            0x8005,
            0x8017,
            0x8029,
            0x8041,
            0x8059,
            0x8073,
            0x808D,
            0x80B3,
            0x2228,
            0x2281,
            0x22CE,
            0x2395,
            0x23BB,
            0x2409,
            0x2495,
            0x2505,
            0x257A,
            *range(0x80D5, 0x8115, 8),
        ]:
            colors = tuple(map(rgb, SKY))
            bitmap = decode_2bpp_sprite(rom, addr)
            self.dots[addr] = [
                (dx, dy, pen)
                for dy, row in enumerate(bitmap.pixels)
                for dx, pen in enumerate(row)
                if pen
            ]
            surf = bitmap.to_surface(colors)
            self.surfaces[addr] = surf
            self.masks[addr] = pygame.mask.from_surface(surf)
        self.beam = pygame.Mask((1, 12), fill=True)
        self.shield = Field()
        self.bombs = []
        self.explosions = []
        self.builder = Flight(0x8649)
        self.flights = [self.builder]
        self.bonus_timer = 16
        self.fire_timer = 0
        self.origin = 0
        self.step = 2
        self.rack_depth = (36, 32, 24, 20, 16)[min(skill_factor, 4)]
        self.cursor = 0
        self.credit = 0
        self.end_on_death = False  # $D946, latched until the mission ends
        self.invasion = False
        self.live = set()
        self.positions = {}
        self.age = 0
        self.drops = []
        # $8936 and $88BA, three passes of eight with alternating traversal.
        self.order = [
            col * 8 + row
            for row in (1, 2, 3)
            for col in (range(8) if row == 2 else range(7, -1, -1))
        ]
        self.building = True

    @property
    def invaders_left(self):
        return len(self.live) + len(self.order) + len(self.drops)

    def fire_quark_laser(self):
        super().fire_quark_laser()
        if self.player_alive and not self.shield.timer and not self.building:
            self.shield.timer = 20

    def slot_depth(self, i):
        # $2E86 and $3047. The first occupied row is normally slot 1.
        return self.rack_depth + 4 * (i & 7)

    def land(self, i):
        self.live.add(i)
        self.positions[i] = (
            self.origin + (i >> 3) * 16,
            312 - 4 * self.slot_depth(i),
        )

    def build(self):
        # $889D waits 7 ticks between launches, $8876 carries the initial vector.
        if self.order and self.age >= 44 and (self.age - 44) % 7 == 0:
            i = self.order.pop(0)
            f = self.builder
            start = (f.side + 0x400, f.depth)
            end = ((i >> 3) * 0x1000, self.slot_depth(i) * 256)
            self.drops.append(
                (i, *start, 0, (end[0] - start[0]) // 8, (end[1] - start[1]) // 8)
            )
        drops = []
        for i, x, y, t, vx, vy in self.drops:
            # $1F20 leaves the division remainder in the initial position.
            tx = (i >> 3) * 0x1000
            ty = self.slot_depth(i) * 256
            t += 1
            if t <= 7:
                x, y = tx - (8 - t) * vx, ty - (8 - t) * vy
            else:
                # $30B5. Snap the column and converge in one or two pixel steps.
                x = tx
                y &= ~63
                if y == ty:
                    self.land(i)
                    continue
                y += 64 if y < ty else -128
            drops.append((i, x, y, t, vx, vy))
        self.drops = drops
        if self.age >= 44 + 24 * 7 + 16 and not drops:
            self.sound("invader_thump")
            self.building = False
            self.shield.timer = 0

    def march(self):
        # $2FED walks one occupied slot at a time. Foreground calls per tick
        # are provisional because the board also spends time drawing vectors.
        self.credit += 5
        while self.credit >= 2 and self.live:
            if self.cursor in self.live:
                # $3054 checks the individual invader before drawing it.
                # At depth zero its last scanline is still on screen.
                if self.slot_depth(self.cursor) < 0:
                    self.invasion = True
                    self.live.clear()  # $3062 clears the invader count
                    return
                self.land(self.cursor)
                self.credit -= 2
            self.cursor += 1
            if self.cursor >= 64:
                self.cursor = 0
                left = -(min(self.live) >> 3) * 16
                right = 66 + (7 - (max(self.live) >> 3)) * 16
                if self.origin == (right if self.step > 0 else left):
                    self.step = -self.step
                    self.rack_depth -= 4
                    # $83F2 sets a latch. $3436 consults it only after death.
                    if self.rack_depth < 9:
                        self.end_on_death = True
                else:
                    self.origin += self.step
                break
        self.credit %= 2

    def launch(self):
        # $852A: select a column from R or use the player's displacement.
        if self.fire_timer:
            self.fire_timer -= 1
        if not self.fire_timer:
            n = self.rng.randrange(16)
            off = (self.side >> 8) - self.origin
            col = ((off >> 4) & 7) if n & 8 and off >= 0 else n & 7
            rows = [i & 7 for i in self.live if i >> 3 == col]
            if rows:
                row = min(rows)
                self.bombs.append(
                    Bomb(
                        self.origin + 16 * col + 7,
                        320 - 4 * (self.rack_depth + 4 * row),
                        self.rng.choice([0, 1]),
                    )
                )
                self.fire_timer = len(self.live) + 6 + self.rng.randrange(64)
        if self.bonus_timer:
            self.bonus_timer -= 1
        else:
            self.flights.append(Flight(self.rng.choice(PATHS)))
            self.bonus_timer = 384 + self.rng.randrange(768)

    def rack_sprite(self, i):
        x, y = self.positions[i]
        base = (0x8059, 0x8059, 0x8029, 0x8005)[i & 7]
        return (
            base + ({0x8059: 26, 0x8029: 24, 0x8005: 18}[base] if x & 2 else 0),
            x,
            y,
        )

    def flight_sprite(self, f):
        return (
            f.image,
            f.side >> 8,
            320 - (f.depth >> 6) - self.surfaces[f.image].get_height(),
        )

    def bomb_sprite(self, b):
        return 0x80D5 + 8 * (b.phase + (0, 1, 2, 3, 2, 1)[(b.age // 6) % 6]), b.x, b.y

    def shot_hit(self, obj):
        a, x, y = obj
        return (
            self.masks[a].overlap(self.beam, (self.laser.x - x, self.laser.y - 6 - y))
            is not None
        )

    def impact(self, points):
        self.explosions.append(Explosion(self.laser.x, self.laser.y))
        self.laser = None
        return points

    def shoot(self):
        if not self.laser:
            return 0
        self.laser.y -= 4
        if self.laser.y <= 30:
            self.laser = None
            return 0
        for b in self.bombs:
            if self.shot_hit(self.bomb_sprite(b)):
                self.bombs.remove(b)
                self.laser = None
                return 0
        for f in self.flights:
            if self.shot_hit(self.flight_sprite(f)):
                if f is self.builder:
                    f.points = 250
                self.flights.remove(f)
                return self.impact(f.points)
        for drop in self.drops:
            i, x, y, *_ = drop
            if self.shot_hit(
                ((0, 0x8059, 0x8029, 0x8005)[i & 7], x >> 8, 312 - (y >> 6))
            ):
                self.drops.remove(drop)
                return self.impact((60, 60, 80, 100)[i & 7])
        for i in sorted(self.live):
            if self.shot_hit(self.rack_sprite(i)):
                self.live.remove(i)
                return self.impact(50)
        return 0

    def update(self, move_dx, move_dy):
        self.age += 1
        self.move(move_dx, move_dy)
        for e in self.explosions:
            e.timer += 1
        self.explosions = [e for e in self.explosions if e.timer < e.max_timer]
        if self.building:
            self.build()
        elif self.player_alive:
            self.march()
            if not self.invasion:
                self.launch()
        self.flights = [f for f in self.flights if f.step()]
        if self.invasion:
            self.laser = None
        points = self.shoot()
        hit = self.invasion
        for b in self.bombs[:]:
            b.y += 2
            b.age += 1
            a, x, y = self.bomb_sprite(b)
            if y >= 312 or self.shield.hit(b):
                self.bombs.remove(b)
            elif (
                self.masks[0x2228].overlap(
                    self.masks[a], (x - self.player_x + 6, y - self.player_y + 8)
                )
                is not None
            ):
                hit = True
                self.bombs.remove(b)
        if self.shield.timer:
            self.shield.timer -= 1
        hit = hit and self.player_alive
        if hit:
            self.player_alive = False
            self.explosions.append(Explosion(self.player_x, self.player_y, 0, 48))
        return dict(points=points, player_hit=hit, cleared=self.invaders_left == 0 and not self.invasion)

    def render(self, surface, frame=None):
        base = phase(self.age if frame is None else frame)

        def draw(a, x, y):
            for dx, dy, pen in self.dots[a]:
                px, py = x + dx, y + dy
                surface.set_at((px, py), ink(base, px, py, pen))

        for x, y in LAND:
            surface.set_at((x, y), rgb(GROUND[2]))

        if not self.building and not self.shield.timer:
            for x, h in enumerate(self.shield.height[:192]):
                if h:
                    for y in range(316 - h, 320 - h):
                        surface.set_at((x, y), ink(base, x, y, 3))
        for i in self.live:
            draw(*self.rack_sprite(i))
        for i, x, y, t, vx, vy in self.drops:
            draw((0, 0x8059, 0x8029, 0x8005)[i & 7], x >> 8, 312 - (y >> 6))
        for f in self.flights:
            if f.image:
                draw(*self.flight_sprite(f))
        for b in self.bombs:
            draw(*self.bomb_sprite(b))
        if self.player_alive:
            draw(0x2228, self.player_x - 6, self.player_y - 8)
        if self.laser:
            surface.fill(rgb(SKY[1]), (self.laser.x, self.laser.y - 6, 1, 12))
        for e in self.explosions:
            a = (0x2395, 0x23BB, 0x2409, 0x2495, 0x2505, 0x257A)[
                e.timer * 6 // e.max_timer
            ]
            draw(a, *self.surfaces[a].get_rect(center=(e.x, e.y)).topleft)
