"""Gorf game loop, cabinet controls and mission transitions."""

from __future__ import annotations

import sys
import pygame

from cabinet_audio import CabinetAudio, START
from mission1_astro import AstroBattlesMission, LOGICAL_H, LOGICAL_W
from mission2_laser import LaserAttackMission, advance_bursts
from mission3_galaxians import GalaxiansMission
from mission4_warp import SpaceWarpMission
from mission5_flagship import FlagShipMission
from rom_loader import GorfROM
from pathlib import Path
from datetime import datetime
from cabinet import Cabinet, MISSIONS
from starfield import Starfield
import mission_display as display
from video import rgb, SKY
from terse_engine import GamePhase, GorfSession

FPS = 60


class GorfArcadeApp:
    def __init__(self, rom: GorfROM, audio=None):
        self.rom = rom
        self.panel = display.Panel(rom)
        self.incoming = None
        self.departure = None
        self.infinite_lives = False
        self.sfx = audio if audio is not None else CabinetAudio(enabled=False)
        self.saved = {}
        self.session = GorfSession()
        self.starfield = Starfield()
        self.current_mission = None
        self.frame_count = 0
        self.cabinet = Cabinet(rom, self.panel, self.sfx)

    def start_turn(self):
        self.sfx.select(START, self.session.current_player.skill_factor)
        self.session.phase = GamePhase.MISSION_INTRO
        self.session.phase_timer = 150
        self.start_mission_instance()
        if self.session.num_players == 1:
            self.session.phase = GamePhase.PLAYING
            self.session.phase_timer = 0
            self.enter_audio()

    def start_mission_instance(self) -> None:
        p = self.session.current_player
        cls = MISSIONS[p.mission]
        if p.mission == 2 and self.incoming:
            self.current_mission = self.incoming
            self.incoming = None
            return
        if (
            p.mission in (1, 2, 3, 4, 5)
            and self.session.active_player_idx in self.saved
        ):
            self.current_mission = self.saved.pop(self.session.active_player_idx)
            self.current_mission.spawn()
            if p.mission == 1:
                self.current_mission.bombs.clear()
            self.current_mission.explosions.clear()
            return
        self.current_mission = cls(self.rom, skill_factor=p.skill_factor, sfx=self.sfx)

    def trigger_mission_clear(self) -> None:
        self.sfx.stop_effects()
        self.sfx.effect("takeoff")
        self.saved.pop(self.session.active_player_idx, None)
        mission = self.session.current_player.mission
        self.session.advance()
        self.departure = display.DEPARTURES.get(mission)
        if mission == 1 and not self.session.alternating:
            self.begin_wipe()
            return
        self.session.phase = GamePhase.MISSION_CLEAR
        self.session.phase_timer = (
            self.departure.duration if self.departure else display.EXIT
        )

    def begin_wipe(self):
        self.session.phase = GamePhase.MISSION_CLEAR
        self.session.phase_timer = display.PLAY
        self.incoming = LaserAttackMission(
            self.rom, self.session.current_player.skill_factor, self.sfx
        )
        # $D0A3 counts down during the fade. $8ED4 can launch on entry.
        self.incoming.launch_wait = 0

    def handle_keydown(self, key: int) -> None:
        if key == pygame.K_F9:
            self.sfx.toggle()
        elif key == pygame.K_5 and not self.session.paused:
            if self.session.phase in (GamePhase.RECORDS, GamePhase.GAME_OVER):
                self.session.phase = GamePhase.ATTRACT
                self.cabinet.reset()
                self.current_mission = None
            if self.session.phase == GamePhase.ATTRACT:
                if not self.session.credits:
                    self.sfx.stop()
                    self.cabinet.reset()
                self.sfx.coin()
            else:
                self.sfx.effect("cnsd")
            self.session.insert_coin()

        elif (
            self.session.phase == GamePhase.ATTRACT
            and not self.session.credits
            and key
            in (
                pygame.K_LEFT,
                pygame.K_RIGHT,
                pygame.K_UP,
                pygame.K_DOWN,
                pygame.K_a,
                pygame.K_d,
                pygame.K_w,
                pygame.K_s,
            )
            and not self.session.paused
        ):
            self.sfx.attract()
        elif key in (pygame.K_1, pygame.K_2) and not self.session.paused:
            if self.session.start_game(1 if key == pygame.K_1 else 2):
                self.saved.clear()
                self.start_turn()
        elif key == pygame.K_F3:
            self.sfx.stop()
            self.sfx.pause(False)
            self.saved.clear()
            self.incoming = None
            self.departure = None
            self.session.cold_reset()
            self.cabinet.reset()
            self.current_mission = None
        elif key == pygame.K_F5:
            self.session.paused = not self.session.paused
            self.sfx.pause(self.session.paused)
        elif (
            key == pygame.K_F6
            and not self.session.paused
            and self.session.phase == GamePhase.PLAYING
        ):
            # Educational shortcut: advance to next mission with level-change animation
            self.trigger_mission_clear()
        elif not self.session.paused and self.session.phase == GamePhase.PLAYING:
            if key in (pygame.K_SPACE, pygame.K_z, pygame.K_LCTRL, pygame.K_RCTRL):
                if self.current_mission:
                    self.current_mission.fire_quark_laser()

    def enter_audio(self):
        self.sfx.enter(
            self.session.current_player.mission,
            getattr(self.current_mission, "building", False),
        )

    def update(self, keys: pygame.key.ScancodeWrapper) -> None:
        if self.session.paused:
            return

        self.sfx.tick()
        self.frame_count += 1
        phase = self.session.phase

        self.starfield.update()
        if phase == GamePhase.ATTRACT:
            self.cabinet.update(self.session)
            return
        if phase == GamePhase.TURN_OVER:
            self.session.phase_timer -= 1
            if self.session.phase_timer <= 0:
                self.start_turn()
            return
        if phase == GamePhase.MISSION_CLEAR and self.departure:
            m = self.current_mission
            m.explosions = advance_bursts(m.explosions)
            if isinstance(m, SpaceWarpMission):
                m.age += 1  # sparkle clock, with the ray geometry held
        elif phase == GamePhase.MISSION_CLEAR and self.incoming:
            m = self.current_mission
            for e in m.explosions:
                e.timer += 1
            m.explosions = [e for e in m.explosions if e.timer < e.max_timer]

        if phase == GamePhase.MISSION_INTRO:
            self.session.phase_timer -= 1
            if self.session.phase_timer <= 0:
                self.session.phase = GamePhase.PLAYING
                self.enter_audio()

        elif phase == GamePhase.PLAYING and self.current_mission:
            dx = (1 if (keys[pygame.K_RIGHT] or keys[pygame.K_d]) else 0) - (
                1 if (keys[pygame.K_LEFT] or keys[pygame.K_a]) else 0
            )
            dy = (1 if (keys[pygame.K_DOWN] or keys[pygame.K_s]) else 0) - (
                1 if (keys[pygame.K_UP] or keys[pygame.K_w]) else 0
            )
            ev = self.current_mission.update(dx, dy)
            if ev["points"]:
                self.session.record_score(int(ev["points"]))
                if not isinstance(self.current_mission, FlagShipMission) or ev[
                    "points"
                ] in (100, 150):
                    self.sfx.effect("pzip" if ev["points"] == 50 else "zpip")
            if ev["player_hit"]:
                p = self.session.current_player
                self.sfx.lost(p.skill_factor, p.lives == 1 and not self.infinite_lives)
                self.session.phase = GamePhase.PLAYER_DYING
                self.session.phase_timer = getattr(
                    self.current_mission, "death_wait", 90
                )
            elif ev["cleared"]:
                self.trigger_mission_clear()

        elif phase == GamePhase.PLAYER_DYING:
            m = self.current_mission
            astro = isinstance(m, AstroBattlesMission)
            squadron = isinstance(
                m,
                (
                    LaserAttackMission,
                    GalaxiansMission,
                    SpaceWarpMission,
                    FlagShipMission,
                ),
            )
            if astro or squadron:
                ev = m.update(0, 0)
                self.session.record_score(int(ev["points"]))
            self.session.phase_timer = max(0, self.session.phase_timer - 1)
            if self.session.phase_timer or (squadron and not m.ready):
                return
            outgoing = self.session.active_player_idx
            lost_mission = astro and m.end_on_death
            finished = squadron and not m.enemies_left
            if (astro and not lost_mission) or (squadron and not finished):
                self.saved[outgoing] = m
            if self.infinite_lives:
                self.session.current_player.lives += 1
            game_over = self.session.on_player_died(advance=lost_mission or finished)
            if not self.session.players[outgoing].lives:
                self.saved.pop(outgoing, None)
            self.sfx.stop_effects()
            if game_over:
                self.session.phase = GamePhase.GAME_OVER
                self.session.phase_timer = 180
            elif self.session.active_player_idx != outgoing:
                if not self.session.players[outgoing].lives:
                    self.session.phase = GamePhase.TURN_OVER
                    self.session.phase_timer = 100
                else:
                    self.start_turn()
            elif finished:
                self.session.phase = GamePhase.MISSION_CLEAR
                self.session.phase_timer = display.EXIT
            elif lost_mission:
                self.begin_wipe()
            else:
                self.start_mission_instance()
                self.session.phase = GamePhase.PLAYING
                self.enter_audio()

        elif phase == GamePhase.MISSION_CLEAR:
            self.session.phase_timer -= 1
            if self.session.phase_timer <= 0:
                if self.departure:
                    self.sfx.stop_effects()
                    self.departure = None
                if self.session.switch_turn():
                    self.start_turn()
                else:
                    self.start_mission_instance()
                    self.session.phase = GamePhase.PLAYING
                    self.sfx.select(START, self.session.current_player.skill_factor)
                    self.enter_audio()

        elif phase in (GamePhase.GAME_OVER, GamePhase.RECORDS):
            self.session.phase_timer -= 1
            if self.session.phase_timer <= 0:
                if phase == GamePhase.GAME_OVER and self.session.badges:
                    self.session.phase = GamePhase.RECORDS
                    self.session.phase_timer = 450
                else:
                    self.session.phase = GamePhase.ATTRACT
                    self.current_mission = None
                    self.cabinet.reset()

    def render(self, surface):
        phase = self.session.phase
        m = self.current_mission
        if phase == GamePhase.MISSION_CLEAR and self.incoming:
            self.panel.wipe(surface, self)
        elif isinstance(
            m, (LaserAttackMission, GalaxiansMission, SpaceWarpMission, FlagShipMission)
        ) and phase in (
            GamePhase.PLAYING,
            GamePhase.PLAYER_DYING,
            GamePhase.MISSION_CLEAR,
        ):
            surface.fill((0, 0, 0))
            self.starfield.render(surface)
            m.render(surface)
            number = self.session.current_player.mission_counter + int(
                phase != GamePhase.MISSION_CLEAR
            )
            mission = (
                5
                if isinstance(m, FlagShipMission)
                else (
                    4
                    if isinstance(m, SpaceWarpMission)
                    else 3 if isinstance(m, GalaxiansMission) else 2
                )
            )
            self.panel.draw(surface, self.session, mission, number, self.frame_count)
            if (
                mission in (3, 4, 5)
                and m.age < (16 if mission == 4 else 15)
                and phase == GamePhase.PLAYING
            ):
                display.fade(surface, m.age // (3 if mission in (3, 5) else 2))
            if phase == GamePhase.MISSION_CLEAR:
                if self.departure:
                    self.departure.draw(surface, self.session.phase_timer)
                elif self.session.phase_timer <= 4:
                    surface.fill((0, 0, 0))
                else:
                    display.fade(surface, (self.session.phase_timer - 4) // 3)
        else:
            self.render_other(surface)
        if self.session.paused:
            self.cabinet.text(surface, "PAUSED", 152)

    def render_other(self, surface):
        phase = self.session.phase
        if isinstance(self.current_mission, AstroBattlesMission) and phase in (
            GamePhase.PLAYING,
            GamePhase.PLAYER_DYING,
            GamePhase.MISSION_CLEAR,
        ):
            surface.fill(rgb(SKY[0]))
            self.current_mission.render(surface, self.frame_count)
            number = self.session.current_player.mission_counter + int(
                phase != GamePhase.MISSION_CLEAR
            )
            self.panel.draw(surface, self.session, 1, number, self.frame_count)
            if phase == GamePhase.MISSION_CLEAR and self.session.phase_timer <= 4:
                surface.fill((0, 0, 0))
            return
        surface.fill((0, 0, 0))
        self.starfield.render(surface)
        if phase == GamePhase.ATTRACT:
            self.cabinet.idle(surface, self.session, self.frame_count)
        else:
            self.cabinet.message(surface, self.session, self.frame_count)


def main() -> None:
    rom = GorfROM()

    pygame.display.init()
    fullscreen = False

    def create_display(is_fullscreen: bool) -> pygame.Surface:
        if is_fullscreen:
            return pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        w, h = pygame.display.get_desktop_sizes()[0]
        scale = max(1, min(w // LOGICAL_W, (h - 80) // LOGICAL_H, 4))
        return pygame.display.set_mode(
            (LOGICAL_W * scale, LOGICAL_H * scale), pygame.RESIZABLE
        )

    window = create_display(fullscreen)
    pygame.display.set_caption("GORF")
    screen = pygame.Surface((LOGICAL_W, LOGICAL_H))
    clock = pygame.time.Clock()

    audio = CabinetAudio(
        speech="--no-speech" not in sys.argv, effects="--no-effects" not in sys.argv
    )
    if "--mute" in sys.argv:
        audio.toggle()
    app = GorfArcadeApp(rom, audio)
    app.infinite_lives = "--infinite-lives" in sys.argv

    elapsed = 0
    while True:
        elapsed += min(clock.tick(120), 100) * FPS
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit(0)
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    pygame.quit()
                    sys.exit(0)
                elif event.key == pygame.K_F12:
                    folder = Path(__file__).resolve().parents[1] / "screenshots"
                    folder.mkdir(exist_ok=True)
                    pygame.image.save(
                        screen,
                        str(
                            folder
                            / datetime.now().strftime("gorf_%Y%m%d_%H%M%S_%f.png")
                        ),
                    )
                elif event.key == pygame.K_F11:
                    fullscreen = not fullscreen
                    window = create_display(fullscreen)
                else:
                    app.handle_keydown(event.key)

        keys = pygame.key.get_pressed()
        while elapsed >= 1000:
            app.update(keys)
            elapsed -= 1000
        app.render(screen)
        target = screen.get_rect().fit(window.get_rect())
        window.fill((0, 0, 0))
        window.blit(pygame.transform.scale(screen, target.size), target)
        pygame.display.flip()


if __name__ == "__main__":
    main()
