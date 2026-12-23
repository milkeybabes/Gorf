"""Laser Attack, $8CAC–$91FF. Two independent laser clocks and one dive clock."""

import random
from dataclasses import dataclass
import pygame
from laser_flight import Anchor, Member, BUG, GORF, GUN
from player import FireBase
from sprites import decode_2bpp_sprite, render_rom_text
from video import SPACE

BURST = (0x25EF, 0x2607, 0x261F, 0x2639, 0x2651)
DEATH = (0x2395, 0x23BB, 0x2409, 0x2505, 0x257A)
SHIP = 0x2228


@dataclass
class Beam:
    x: int
    length: int
    age: int = 0

    @property
    def rect(self):
        # $8F9D. The same XOR pass writes then removes one byte per tick.
        start = 320 - 4 * self.length
        top = start + 4 * max(0, self.age - self.length - 1)
        bottom = start + 4 * min(self.age, self.length)
        return pygame.Rect(self.x, top, 1, max(0, bottom - top))


@dataclass
class Burst:
    center: tuple
    points: int
    age: int = 0


def advance_bursts(bursts):
    # $32BC continues the explosion and points display during takeoff.
    for burst in bursts:
        burst.age += 1
    return [b for b in bursts if b.age < (25 if b.points == 50 else 53)]


class LaserAttackMission(FireBase):
    # $90DC lets the base move well above the Astro Battles shield line.
    death_wait = 144
    min_side = 0x900
    max_depth = 0x2000

    def __init__(self, rom, skill_factor=0, sfx=None):
        self.sfx = sfx
        self.skill_factor = self.hardness = skill_factor
        self.rng = random.Random()
        self.anchors = [Anchor(0, 0x2000, 0), Anchor(1, 0x7000, 3)]
        self.teams = [[Member(anchor, i) for i in range(5)] for anchor in self.anchors]
        self.enemies = [m for pair in zip(*self.teams) for m in pair]
        self.beams = []
        self.explosions = []
        self.age = 0
        self.launch_wait = 19
        self.images = {}
        self.masks = {}
        for addr in (*BUG, GORF, GUN, SHIP, *BURST, *DEATH):
            src = decode_2bpp_sprite(rom, addr).to_surface(SPACE)
            for mirror in (False, True):
                image = pygame.transform.flip(src, mirror, False)
                self.images[addr, mirror] = image
                self.masks[addr, mirror] = pygame.mask.from_surface(image)
        self.scores = {
            p: render_rom_text(rom, str(p), SPACE, 1, spacing=0) for p in (100, 300)
        }
        self.bolt = pygame.Mask((1, 12), fill=True)
        self.spawn()

    def spawn(self):
        super().spawn()
        self.death_age = 0

    @property
    def enemies_left(self):
        return sum(m.alive for m in self.enemies)

    @property
    def ready(self):
        return all(not m.alive or m.mode == "attached" for m in self.enemies)

    def schedule(self):
        # $8E63 selects a single candidate. A failed selection retries next tick.
        if self.launch_wait:
            self.launch_wait -= 1
        if not self.launch_wait:
            i = self.rng.randrange(8)
            m = self.teams[i >> 2][i & 3]
            if m.alive and m.mode == "attached" and 32 <= m.side >> 8 < 176:
                self.sound("dive")
                m.launch(self.rng.choice((-1, 1)))
                self.launch_wait = 32 + self.rng.randrange(
                    (128, 64, 1)[min(2, self.hardness)]
                )
        # $903C. A destroyed gun leaves its group's flight controller active.
        for a, team in zip(self.anchors, self.teams):
            if not a.wait:
                a.firing = not a.firing and team[4].alive
                if a.firing:
                    a.vx = a.vd = 0
                    length = a.depth >> 8
                    self.sound("laser_shot")
                    self.beams.append(Beam((a.side >> 8) + 21, length))
                    a.wait = length + 1
                else:
                    a.fly(self)
            a.move()
            a.wait -= 1

    def sprite(self, m):
        key = m.image, m.mirror
        rect = self.images[key].get_rect(bottomleft=(m.side >> 8, 320 - (m.depth >> 6)))
        return key, rect

    def collisions(self):
        ship = self.masks[SHIP, False]
        x, y = self.player_x - 6, self.player_y - 8
        hit = False
        points = 0
        for b in self.beams:
            line = b.rect
            if self.player_alive and x <= line.x < x + ship.get_size()[0]:
                hit |= any(
                    ship.get_at((line.x - x, row - y))
                    for row in range(
                        max(line.top, y), min(line.bottom, y + ship.get_size()[1])
                    )
                )
        for m in self.enemies:
            if not m.alive or m.age < 0:
                continue
            key, rect = self.sprite(m)
            mask = self.masks[key]
            if self.laser and mask.overlap(
                self.bolt, (self.laser.x - rect.x, self.laser.y - 6 - rect.y)
            ):
                self.laser = None
            elif (
                self.player_alive
                and not hit
                and mask.overlap(ship, (x - rect.x, y - rect.y))
            ):
                hit = True
            else:
                continue
            m.alive = False
            value = 300 if m.slot == 4 else 100
            self.explosions.append(Burst(rect.center, value))
            points += value
        if hit:
            for a in self.anchors:
                a.vx = a.vd = 0
            self.player_alive = False
            self.death_age = 0
        return points, hit

    def update(self, dx, dy):
        self.age += 1
        self.explosions = advance_bursts(self.explosions)
        self.move(dx, dy)
        if self.player_alive and self.enemies_left:
            if self.age % 1200 == 0 or not any(t[4].alive for t in self.teams):
                self.hardness = min(255, self.hardness + 1)
            self.schedule()
        elif not self.player_alive:
            self.death_age += 1
            self.launch_wait = max(0, self.launch_wait - 1)
            for a in self.anchors:
                a.wait = max(0, a.wait - 1)
        for b in self.beams:
            b.age += 1
        self.beams = [b for b in self.beams if b.rect.height]
        for m in self.enemies:
            if m.alive:
                m.step(self)
        if self.laser:
            self.laser.y -= 4
            if self.laser.y <= 30:
                self.laser = None
        points, hit = self.collisions()
        return dict(
            points=points,
            player_hit=hit,
            cleared=not self.enemies_left,
        )

    def render(self, surface, show_player=True):
        for b in self.beams:
            surface.fill(SPACE[1], b.rect)
        for m in self.enemies:
            if m.alive and m.age >= 0:
                key, rect = self.sprite(m)
                surface.blit(self.images[key], rect)
        if self.laser:
            surface.fill(SPACE[1], (self.laser.x, self.laser.y - 6, 1, 12))
        for e in self.explosions:
            img = (
                self.images[BURST[e.age // 5], False]
                if e.age < 25
                else self.scores[e.points]
            )
            surface.blit(img, img.get_rect(center=e.center))
        if not show_player:
            return
        if self.player_alive:
            surface.blit(
                self.images[SHIP, False], (self.player_x - 6, self.player_y - 8)
            )
        elif self.death_age < 80:
            img = self.images[DEATH[self.death_age // 16], bool(self.death_age & 8)]
            surface.blit(img, img.get_rect(center=(self.player_x, self.player_y)))
