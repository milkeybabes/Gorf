"""Upright cabinet. Z80 X is depth (64 units per pixel), Y is lateral (256)."""

from dataclasses import dataclass


@dataclass
class LaserBolt:
    x: int
    y: int
    vy: int = -4
    active: bool = True


class FireBase:
    min_side = 0x500
    max_depth = 0xC00

    sfx = None

    def sound(self, name):
        if self.sfx:
            self.sfx.effect(name)

    def spawn(self):
        # $3346 / $8424. Keep the fractional byte even when no motion is visible.
        self.side = 0x5700
        self.depth = 0x0600
        self.player_alive = True
        self.laser = None
        self.project()

    def project(self):
        self.player_x = (self.side >> 8) + 6
        self.player_y = 312 - (self.depth >> 6)

    def move(self, dx, dy):
        if not self.player_alive:
            return
        # $3304, $1E54. Upper limit compares high byte with >=, lower with <.
        fast = self.skill_factor != 0
        self.side = min(
            0xB000, max(self.min_side, self.side + dx * (0x120 if fast else 0x100))
        )
        self.depth = min(
            self.max_depth, max(0x500, self.depth - dy * (0x36 if fast else 0x30))
        )
        self.project()

    def fire_quark_laser(self):
        if self.player_alive:
            # $2A56 adds $0500 and $0700. $2401 is a 12 by 1 strip after rotation.
            self.sound("player_shot")
            self.laser = LaserBolt(self.player_x + 1, self.player_y - 18)
