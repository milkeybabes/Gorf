"""Space Warp. One flight vector, a launch counter and independent missiles."""

import random
import pygame
from mission2_laser import advance_bursts, BURST, DEATH, SHIP, Burst
from player import FireBase
from sprites import decode_2bpp_sprite, render_rom_text
from video import SPACE, RED, phase, intensity
from warp_flight import Attacker, Missile, FIGHTER, SAUCER, ROBOT, MISSILE
from warp_rays import Rays

# $A155. Launches remove dots in reverse order, inner four first on later ranks.
COUNTER = (
    (100, 113),
    (103, 114),
    (105, 116),
    (106, 119),
    (105, 122),
    (103, 124),
    (100, 125),
    (97, 124),
    (95, 122),
    (94, 119),
    (95, 116),
    (97, 114),
    (102, 117),
    (102, 121),
    (98, 121),
    (98, 117),
)


class SpaceWarpMission(FireBase):
    max_depth = 0x1C00
    death_wait = 144

    def __init__(self, rom, skill_factor=0, sfx=None):
        self.sfx = sfx
        self.skill_factor = self.hardness = skill_factor
        self.rng = random.Random()
        self.age = 0
        self.rays = Rays()
        self.remaining = 16 if skill_factor else 12
        self.launch_wait = 64
        self.fire_wait = 80
        self.attacker = None
        self.shots = []
        self.explosions = []
        self.images = {}
        self.masks = {}
        self.sparkles = {}
        addresses = {SHIP, *BURST, *DEATH}
        for sequence in (FIGHTER, SAUCER, ROBOT, MISSILE):
            addresses.update(addr for addr, _ in sequence)
        for addr in addresses:
            src = decode_2bpp_sprite(rom, addr).to_surface(SPACE)
            for mirror in (False, True):
                key = addr, mirror
                img = pygame.transform.flip(src, mirror, False)
                self.images[key] = img
                self.masks[key] = pygame.mask.from_surface(img)
                self.sparkles[key] = [
                    (x, y)
                    for x in range(img.get_width())
                    for y in range(img.get_height())
                    if img.get_at((x, y))[:3] == SPACE[3]
                ]
        self.bolt = pygame.Mask((1, 12), fill=True)
        self.score = render_rom_text(rom, "100", SPACE, 1, spacing=0)
        self.spawn()

    def spawn(self):
        super().spawn()
        self.death_age = 0
        self.shots.clear()

    @property
    def enemies_left(self):
        return self.remaining + int(self.attacker is not None)

    @property
    def ready(self):
        return self.attacker is None

    def launch(self):
        # $A322. A ship uses up its dot even if it eventually escapes.
        self.sound("ship_spiral")
        self.remaining -= 1
        self.fire_wait += 17
        pick = self.rng.randrange
        sequence = ROBOT if not pick(4) else SAUCER if pick(2) else FIGHTER
        self.attacker = Attacker(pick(8), bool(pick(2)), sequence)
        self.attacker.step(2 if self.skill_factor else 1)
        self.attacker.age = -1  # $2406, the blank entry frame

    def retire(self):
        self.attacker = None
        self.launch_wait = 16 + self.rng.randrange(32)

    def shoot(self):
        self.sound("fireblast")
        self.shots.append(Missile.aim(self.attacker, self))
        # $A404. The first rank has a ceiling on the repeat rate.
        i = min(self.hardness, 3 if self.skill_factor else 1)
        self.fire_wait = (40, 32, 28, 26)[i] + self.rng.randrange((80, 40, 38, 36)[i])
        if self.hardness > 1 and self.rng.randrange(5) == 0:
            self.fire_wait = 8

    def sprite(self, obj):
        key = obj.image, obj.mirror
        return key, self.images[key].get_rect(
            bottomleft=(obj.side >> 8, 320 - (obj.depth >> 6))
        )

    def collisions(self):
        # $A000, $A03A, $A05C. Bolts pass through missiles.
        x, y = self.player_x - 6, self.player_y - 8
        ship = self.masks[SHIP, False]
        hit = False
        points = 0
        if self.player_alive:
            for shot in self.shots:
                key, r = self.sprite(shot)
                if self.masks[key].overlap(ship, (x - r.x, y - r.y)):
                    self.shots.remove(shot)
                    hit = True
                    break
        if self.attacker and self.attacker.image:
            key, r = self.sprite(self.attacker)
            mask = self.masks[key]
            if self.laser and mask.overlap(
                self.bolt, (self.laser.x - r.x, self.laser.y - 6 - r.y)
            ):
                self.laser = None
                points = 100
            elif (
                self.player_alive and not hit and mask.overlap(ship, (x - r.x, y - r.y))
            ):
                hit = True
                points = 100
            if points:
                self.explosions.append(Burst(r.center, points))
                self.retire()
        if hit:
            self.player_alive = False
        return points, hit

    def update(self, move_dx, move_dy):
        self.age += 1
        self.move(move_dx, move_dy)
        self.rays.update(self.age, self.rng)
        if not self.player_alive:
            self.death_age += 1
        if self.age >= 1200 and (self.age - 1200) % 1025 == 0:
            self.hardness += 1
        self.explosions = advance_bursts(self.explosions)
        self.shots = [s for s in self.shots if s.step()]
        self.fire_wait = max(0, self.fire_wait - 1)
        if self.attacker:
            speed = 2 if self.skill_factor or not self.player_alive else 1
            if not self.attacker.step(speed):
                self.retire()
            elif self.player_alive and not self.fire_wait:
                self.shoot()
        else:
            self.launch_wait = max(0, self.launch_wait - 1)
            if self.player_alive and self.remaining and not self.launch_wait:
                self.launch()
        if self.laser:
            self.laser.y -= 4
            if self.laser.y <= 30:
                self.laser = None
        points, hit = self.collisions()
        return dict(
            points=points,
            player_hit=hit,
            cleared=not self.enemies_left and not self.launch_wait,
        )

    def render(self, surface):
        base = phase(self.age)

        def sparkle(x, y):
            surface.set_at((x, y), RED[intensity(base, x, y)])

        def draw(key, rect):
            surface.blit(self.images[key], rect)
            for x, y in self.sparkles[key]:
                sparkle(rect.x + x, rect.y + y)

        for x, y in self.rays.pixels:
            sparkle(x, y)
        for p in COUNTER[: self.remaining]:
            surface.set_at(p, SPACE[2])
        if self.attacker and self.attacker.image:
            draw(*self.sprite(self.attacker))
        for shot in self.shots:
            draw(*self.sprite(shot))
        if self.laser:
            surface.fill(SPACE[1], (self.laser.x, self.laser.y - 6, 1, 12))
        for e in self.explosions:
            if e.age < 25:
                key = BURST[e.age // 5], False
                draw(key, self.images[key].get_rect(center=e.center))
            else:
                surface.blit(self.score, self.score.get_rect(center=e.center))
        if self.player_alive:
            surface.blit(
                self.images[SHIP, False], (self.player_x - 6, self.player_y - 8)
            )
        elif self.death_age < 80:
            key = DEATH[self.death_age // 16], bool(self.death_age & 8)
            draw(key, self.images[key].get_rect(center=(self.player_x, self.player_y)))
