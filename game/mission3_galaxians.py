"""Mission 3. Progressive formation drawing, individual sorties and escort attacks."""

import random
from dataclasses import dataclass
import pygame
from galaxian_flight import Alien, MASKS, WINGS, POSES, GROUPS, GORF
from mission2_laser import advance_bursts, BURST, DEATH, SHIP, Burst
from player import FireBase
from sprites import decode_2bpp_sprite, render_rom_text
from video import SPACE


@dataclass
class Shot:
    x: int
    depth: int
    drift: int
    age: int = 0

    @property
    def rect(self):
        # $9666 alternates $05 and $50 before moving one video byte.
        return pygame.Rect(self.x, 316 - 4 * self.depth + 2 * (self.age & 1), 1, 2)

    def step(self):
        self.age += 1
        if not self.age & 1:
            self.x += self.drift
            self.depth -= 1


# $9D3C waits 50, 40 and 30 ticks between allocations. The extra
# foreground time is estimated separately from the captured row arrivals.
ROW_STARTS = (31, 31 + 50 + 4, 31 + 50 + 4 + 40 + 10, 31 + 50 + 4 + 40 + 10 + 30 + 2)


class GalaxiansMission(FireBase):
    max_depth = 0x1700  # $976A
    death_wait = 144

    def __init__(self, rom, skill_factor=0, sfx=None):
        self.sfx = sfx
        self.skill_factor = self.hardness = skill_factor
        self.rng = random.Random()
        self.aliens = {
            8 * c + r: Alien(8 * c + r)
            for c, mask in enumerate(MASKS)
            for r in range(1, 5)
            if mask & 1 << r
        }
        self.origin = 2
        self.credit = 0
        self.direction = 2
        self.cursor = 0
        self.age = 0
        self.launch_wait = 0
        self.shots = []
        self.explosions = []
        self.images = {}
        self.masks = {}
        addresses = {SHIP, *BURST, *DEATH, *GORF}
        for table in (*WINGS.values(), *POSES.values()):
            addresses.update(table)
        for addr in addresses:
            src = decode_2bpp_sprite(rom, addr).to_surface(SPACE)
            for mirror in (False, True):
                key = addr, mirror
                self.images[key] = pygame.transform.flip(src, mirror, False)
                self.masks[key] = pygame.mask.from_surface(self.images[key])
        self.bolt = pygame.Mask((1, 12), fill=True)
        self.scores = {
            p: render_rom_text(rom, str(p), SPACE, 1, spacing=0)
            for p in (60, 80, 100, 300)
        }
        self.spawn()

    def spawn(self):
        super().spawn()
        self.death_age = 0
        self.shots.clear()

    @property
    def enemies_left(self):
        return sum(a.alive for a in self.aliens.values())

    @property
    def ready(self):
        return all(not a.alive or a.mode == "rack" for a in self.aliens.values())

    def home(self, a):
        return self.origin + 16 * a.column

    def edges(self):
        cols = [a.column for a in self.aliens.values() if a.alive]
        return min(cols), max(cols)

    def march(self):
        # $2FED visits one occupied slot per call. A diver retains its place.
        live = [i for i, a in self.aliens.items() if a.alive and a.mode != "waiting"]
        if not live:
            return
        # Roughly six visible slot visits per five frames once assembled.
        # The draw lists also service incoming vectors during the build.
        self.credit += 6
        while self.credit >= 5:
            self.credit -= 5
            slot = next((i for i in live if i >= self.cursor), live[0])
            a = self.aliens[slot]
            if a.mode == "rack":
                a.settle(self.home(a))
            self.cursor = slot + 1
            if slot == live[-1]:
                self.cursor = 0
                left, right = self.edges()
                limit = -16 * left if self.direction < 0 else 66 + 16 * (7 - right)
                # $9629 reverses on equality and holds for that traversal.
                if self.origin == limit:
                    self.direction = -self.direction
                else:
                    self.origin += self.direction

    def try_launch(self, pick):
        # $9B21 maps a random nibble to an edge fighter or one of four groups.
        if pick < 12:
            side = (pick + 1) // 2
            left, right = self.edges()
            slot = 8 * left - 1 + side if side < 4 else 8 * right - 4 + side
            a = self.aliens.get(slot)
            if not a or not a.alive or a.mode != "rack" or not 30 <= self.home(a) < 148:
                return
            a.launch(-1 if side < 4 else 1)
            delay = 16
        else:
            gate, sign, record = GROUPS[pick - 12]
            if not 20 <= gate + self.origin // 2 < 76:
                return
            group = [
                (self.aliens[i], offset) for i, offset in record if self.aliens[i].alive
            ]
            if not group or any(a.mode != "rack" for a, _ in group):
                return
            for a, offset in group:
                a.launch(sign, offset)
            delay = 80
        self.sound("galaxian_attack")
        # $9A40 removes the delay when the last five are left.
        if self.enemies_left >= 6:
            self.launch_wait = self.enemies_left
            if self.hardness == 0:
                self.launch_wait += delay + self.rng.randrange(128)
            elif self.hardness == 1:
                self.launch_wait += self.rng.randrange(64)

    def fire_enemy(self, a):
        if not self.player_alive or len(self.shots) >= min(20, 16 + self.skill_factor):
            return
        target = (
            self.side >> 8 if self.rng.randrange(2) else 24 + self.rng.randrange(128)
        )
        delta = (target >> 2) - (a.side >> 10)
        drift = -1 if delta < -3 else 1 if delta >= 3 else 0
        self.shots.append(Shot((a.side >> 8) + 6, a.depth >> 8, drift))

    def sprite(self, a):
        key = a.image, a.mirror
        return key, self.images[key].get_rect(
            bottomleft=(a.side >> 8, 320 - (a.depth >> 6))
        )

    def collisions(self):
        x, y = self.player_x - 6, self.player_y - 8
        ship = self.masks[SHIP, False]
        hit = False
        if self.player_alive:
            for shot in self.shots:
                r = shot.rect
                if x <= r.x < x + 13 and any(
                    ship.get_at((r.x - x, j - y))
                    for j in range(max(y, r.top), min(y + 16, r.bottom))
                ):
                    hit = True
                    break
        points = 0
        for a in self.aliens.values():
            if not a.visible:
                continue
            key, rect = self.sprite(a)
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
            a.alive = False
            value = 50 if a.mode == "rack" else (0, 60, 80, 100, 300)[a.row]
            self.explosions.append(Burst(rect.center, value))
            points += value
        if hit:
            self.player_alive = False
            self.death_age = 0
        return points, hit

    def tick(self, dx, dy):
        self.age += 1
        self.move(dx, dy)
        if not self.player_alive:
            self.death_age += 1
        if self.age >= 1200 and (self.age - 1200) % 1025 == 0:
            self.hardness += 1
        if self.launch_wait:
            self.launch_wait -= 1
        # $9D3C builds the bottom row first, waiting 50, 40 and 30 ticks.
        if self.age in ROW_STARTS:
            row = ROW_STARTS.index(self.age) + 1
            for a in self.aliens.values():
                if a.row == row:
                    a.enter()
        if (
            self.age >= ROW_STARTS[-1]
            and self.player_alive
            and self.enemies_left
            and not self.launch_wait
        ):
            self.try_launch(self.rng.randrange(16))
        self.explosions = advance_bursts(self.explosions)
        for s in self.shots:
            s.step()
        self.shots = [s for s in self.shots if s.depth >= 3 and 0 <= s.x < 204]
        for a in self.aliens.values():
            if a.alive:
                a.step(self)
        if self.laser:
            self.laser.y -= 4
            if self.laser.y <= 30:
                self.laser = None
        return self.collisions()

    def update(self, move_dx, move_dy):
        # Approximate logical timer service separately from rack drawing.
        if self.age >= 70 and self.player_alive:
            self.march()
        points, hit = self.tick(move_dx, move_dy)
        return dict(
            points=points,
            player_hit=hit,
            cleared=not self.enemies_left,
        )

    def render(self, surface):
        for a in self.aliens.values():
            if a.visible:
                key, rect = self.sprite(a)
                surface.blit(self.images[key], rect)
        for s in self.shots:
            surface.fill(SPACE[1], s.rect)
        if self.laser:
            surface.fill(SPACE[1], (self.laser.x, self.laser.y - 6, 1, 12))
        for e in self.explosions:
            image = (
                self.images[BURST[e.age // 5], False]
                if e.age < 25
                else self.scores[e.points]
            )
            surface.blit(image, image.get_rect(center=e.center))
        if self.player_alive:
            surface.blit(
                self.images[SHIP, False], (self.player_x - 6, self.player_y - 8)
            )
        elif self.death_age < 80:
            image = self.images[DEATH[self.death_age // 16], bool(self.death_age & 8)]
            surface.blit(image, image.get_rect(center=(self.player_x, self.player_y)))
