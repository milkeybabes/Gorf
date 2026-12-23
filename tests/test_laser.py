"""Source vectors, raster checks, and cabinet play through Laser Attack."""

import sys
import unittest
from collections import defaultdict
from pathlib import Path
import pygame

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game"))
from gorf_game import GorfArcadeApp, GamePhase
from mission2_laser import LaserAttackMission
from mission_display import PLAY, BLACK
from rom_loader import GorfROM
from video import SPACE, SKY, rgb


class LaserTests(unittest.TestCase):
    def setUp(self):
        self.rom = GorfROM()
        self.m = LaserAttackMission(self.rom)
        self.m.rng.seed(9)

    def test_positions(self):
        for i, team in enumerate(self.m.teams):
            expected = [(32, 136), (48, 136), (64, 136), (48, 116), (48, 148)]
            self.assertEqual(
                [self.m.sprite(m)[1].topleft for m in team],
                [(x + 80 * i, y) for x, y in expected],
            )
        for i in range(180):
            self.m.move(-1, -1)
        self.assertEqual((self.m.side, self.m.depth), (0x900, 0x2000))

    def test_beam_passes(self):
        m = self.m
        for i in range(4):
            m.update(0, 0)
        self.assertEqual(
            [tuple(b.rect) for b in m.beams], [(53, 160, 1, 16), (133, 160, 1, 4)]
        )
        for i in range(36):
            m.update(0, 0)
        self.assertEqual(m.beams[0].rect.bottom, 320)
        m.update(0, 0)
        m.update(0, 0)
        self.assertEqual(tuple(m.beams[0].rect), (53, 164, 1, 156))
        self.assertFalse(m.anchors[0].firing)
        self.assertTrue(m.anchors[1].firing)

    def test_vector_samples(self):
        # Sampled at $D400 in the parent set, positive launch from the left slot.
        bug = self.m.teams[0][0]
        bug.launch(1)
        samples = {
            8: (11668, 40, 9288, 144),
            24: (11900, -8, 11864, 176),
            52: (10458, -92, 15168, 64),
        }
        for tick in range(1, 53):
            bug.step(self.m)
            if tick in samples:
                self.assertEqual((bug.depth, bug.vd, bug.side, bug.vx), samples[tick])

    def start(self):
        app = GorfArcadeApp(self.rom)
        app.handle_keydown(pygame.K_5)
        app.handle_keydown(pygame.K_1)
        while app.session.phase != GamePhase.PLAYING:
            app.update(defaultdict(int))
        app.handle_keydown(pygame.K_F6)
        app.incoming.rng.seed(9)
        return app

    def test_wipe_and_first_playable_raster(self):
        app = self.start()
        screen = pygame.Surface((204, 320))
        app.session.current_player.score = 1530
        app.session.high_score = 0
        for t in range(PLAY):
            app.render(screen)
            if t == 80:
                self.assertEqual(screen.get_at((90, 60))[:3], (0, 0, 0))
                self.assertEqual(screen.get_at((90, 240))[:3], rgb(SKY[0]))
            if t == BLACK:
                self.assertFalse(any(pygame.image.tobytes(screen, "RGB")))
            app.update(defaultdict(int))
        self.assertEqual(app.session.phase, GamePhase.PLAYING)
        app.frame_count = 0
        app.render(screen)
        raster = pygame.image.tobytes(screen.subsurface((0, 0, 192, 320)), "RGB")
        pixels = list(zip(raster[::3], raster[1::3], raster[2::3]))
        self.assertEqual([pixels.count(c) for c in SPACE[1:]], [1456, 263, 162])

    def test_beam_death(self):
        app = self.start()
        for _ in range(PLAY):
            app.update(defaultdict(int))
        m = app.current_mission
        m.teams[1][4].alive = False
        m.side = 47 << 8
        m.project()
        for _ in range(35):
            app.update(defaultdict(int))
        self.assertEqual(app.session.phase, GamePhase.PLAYER_DYING)
        for _ in range(600):
            if app.session.phase == GamePhase.PLAYING:
                break
            app.update(defaultdict(int))
        self.assertIs(app.current_mission, m)
        self.assertTrue(m.ready and m.player_alive)
        self.assertEqual((m.enemies_left, app.session.current_player.lives), (9, 2))

    def test_clear_with_controls(self):
        app = self.start()
        app.infinite_lives = True
        for _ in range(PLAY):
            app.update(defaultdict(int))
        m = app.current_mission
        deaths = 0
        for tick in range(5000):
            keys = defaultdict(int)
            if app.current_mission is not m:
                break
            if app.session.phase == GamePhase.PLAYING and m.enemies_left:
                rects = [m.sprite(q)[1] for q in m.enemies if q.alive]
                target = min(rects, key=lambda r: abs(r.centerx - m.player_x))
                dx = target.centerx - m.player_x - 1
                if dx:
                    keys[pygame.K_LEFT if dx < 0 else pygame.K_RIGHT] = 1
                if not m.laser and abs(dx) <= 2:
                    app.handle_keydown(pygame.K_SPACE)
            was_alive = m.player_alive
            app.update(keys)
            deaths += was_alive and not m.player_alive
        self.assertGreater(deaths, 0)
        self.assertEqual(m.enemies_left, 0)
        self.assertEqual(app.session.phase, GamePhase.PLAYING)
        p = app.session.current_player
        self.assertEqual((p.mission, p.score, p.lives), (3, 1400, 3))
