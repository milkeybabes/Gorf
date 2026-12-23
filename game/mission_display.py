"""Shared score panel and the Astro Battles to Laser Attack handoff."""

from dataclasses import dataclass
import pygame
from sprites import decode_2bpp_sprite, render_rom_text
from video import rgb, SPACE, GROUND
from terse_engine import MISSION_NAMES

# Capture calibration in ticks from the last hit. $8A17 steps port 9 from 44 to 1.
WIPE_START = 24
BLACK = 148
STARS = 160
FADE = 166
PLAY = 189
EXIT = 20

# $34F7 calls TAKEOFF, then $34F9 passes $30 to the timer loop at $32E9.
# The loop services score bursts while the sound plays. $3728 fades afterwards.
TAKEOFF_WAIT = 0x30


@dataclass(frozen=True)
class Departure:
    overhead: int
    dark: int

    @property
    def duration(self):
        return TAKEOFF_WAIT + self.overhead + 18 + self.dark

    def draw(self, surface, remaining):
        if remaining <= self.dark:
            surface.fill((0, 0, 0))
        elif remaining <= self.dark + 18:
            fade(surface, max(0, (remaining - self.dark - 4) // 3))


# Scheduler overhead and dark intervals measured against the supplied AVI.
DEPARTURES = {2: Departure(1, 23), 3: Departure(2, 14), 4: Departure(10, 16)}


def fade(screen, level):
    # $3630/$3672. Step the low three bits independently, keeping the hue.
    with pygame.PixelArray(screen) as pixels:
        for colour in (0x75, 0xFC, 0x4A):
            pixels.replace(rgb(colour), rgb((colour & 248) + min(level, colour & 7)))


class Panel:
    def __init__(self, rom):
        self.rom = rom
        self.cache = {}
        self.life = decode_2bpp_sprite(rom, 0x225E)
        self.ship = decode_2bpp_sprite(rom, 0x2228).to_surface(tuple(map(rgb, GROUND)))
        self.icons = {
            pal: self.life.to_surface(pal) for pal in (SPACE, tuple(map(rgb, GROUND)))
        }

        # $2204/$2216 are twelve-bit columns with the bottom pixel first.
        self.badges = {}
        for pal in self.icons:
            for i, addr in enumerate((0x2204, 0x2216)):
                badge = pygame.Surface((8, 12))
                for x in range(8):
                    column = int.from_bytes(rom.read_bytes(addr + 2 + 2 * x, 2), "big")
                    for y in range(12):
                        if column & (16 << y):
                            badge.set_at((x, y), pal[1])
                self.badges[pal, i] = badge

    def draw(
        self,
        surface,
        session,
        mission,
        number,
        frame,
        *,
        offset=0,
        idle=False,
        show_lives=True
    ):
        p = session.current_player
        pal = SPACE if mission != 1 else tuple(map(rgb, GROUND))

        def label(text, x, y, pen=1):
            key = text, pal, pen
            if key not in self.cache:
                if len(self.cache) > 256:
                    self.cache.clear()
                self.cache[key] = render_rom_text(self.rom, text, pal, pen, spacing=1)
            surface.blit(self.cache[key], (x, y - 4 + offset))

        label("MISSION:", 61, 0)
        label(str(number), 124, 0)
        for i, player in enumerate(session.players):
            right = (42, 192)[i]
            if idle or player is not p or frame % 64 < 48:
                left = (16, 166)[i]
                surface.blit(self.badges[pal, i], (left, offset))
            score = str(player.score or "000000")
            label(score, right - 7 * len(score), 16)
        high = str(session.high_score or "000000")
        label(high, 117 - len(high) * 7, 14)
        if idle:
            label("GAME OVER", 64, 28)
            if mission:
                label(MISSION_NAMES[mission], 80, 304, 1 if mission != 1 else 2)
            return
        if not show_lives:
            return
        for i in range(min(5, max(0, p.lives - 1))):
            surface.blit(self.icons[pal], (14 * i, 304))
        if mission:
            label(MISSION_NAMES[mission], 80, 304, 1 if mission != 1 else 2)

    def wipe(self, screen, app):
        elapsed = PLAY - app.session.phase_timer
        m = app.current_mission
        screen.fill((0, 0, 0))
        if elapsed < 20:
            screen.fill(rgb(GROUND[0]))
            m.render(screen, app.frame_count)
            self.draw(
                screen,
                app.session,
                1,
                app.session.current_player.mission_counter,
                app.frame_count,
            )
        elif elapsed < BLACK:
            split = min(44, max(0, 44 - (elapsed - WIPE_START) * 44 // 120))
            if split:
                screen.fill(rgb(GROUND[0]), (0, 320 - 8 * split, 204, 8 * split))
            if m.player_alive:
                screen.blit(self.ship, (m.player_x - 6, m.player_y - 8))
            self.draw(
                screen,
                app.session,
                1,
                app.session.current_player.mission_counter,
                app.frame_count,
            )
        elif elapsed >= STARS:
            app.starfield.render(screen)
            if elapsed >= FADE:
                app.incoming.render(screen, show_player=False)
                self.draw(
                    screen,
                    app.session,
                    2,
                    app.session.current_player.mission_counter + 1,
                    app.frame_count,
                )
                fade(screen, min(5, (elapsed - FADE) * 2 // 5))
