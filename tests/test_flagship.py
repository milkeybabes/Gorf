"""Mission five. Exercise the picture in both orientations and a complete rank change."""

import sys
from pathlib import Path
import unittest
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game"))
import pygame
from rom_loader import GorfROM
from gorf_game import GorfArcadeApp, GamePhase
from mission5_flagship import FlagShipMission
from mission1_astro import AstroBattlesMission
from flagship_flight import Fragment, Fireball


class FlagTests(unittest.TestCase):
    def setUp(self):
        self.m = FlagShipMission(GorfROM())
        self.m.rng.seed(8)

    def test_sweep_and_reversal(self):
        h = self.m.hull
        for _ in range(192):
            h.step()
        self.assertEqual((h.side, h.depth, h.vx), (0x8800, 0x3E80, -64))
        for _ in range(192):
            h.step()
        self.assertEqual((h.side, h.depth, h.vx), (0x1000, 0x3D00, 64))
        for _ in range(5 * 384):
            h.step()
        self.assertEqual((h.depth, h.vd), (0x2E00, 2))

    def test_mirrored_damage(self):
        h = self.m.hull
        piece, core = h.strike(28)
        self.assertFalse(core)
        # $BA, $AA, $A8 contain eleven nonzero pixel pairs.
        self.assertEqual(len(piece.dots), 11)
        self.assertEqual([h.data[6 * i] for i in (34, 35, 36)], [0, 0, 0])
        for _ in range(192):
            h.step()
        self.assertFalse(h.strike(35)[1])
        self.assertTrue(h.strike(35)[1])

    def test_barrier_and_recall(self):
        m = self.m
        self.assertEqual(
            [268 - m.shield.height[x] for x in (0, 40, 85, 102, 170)],
            [131, 156, 168, 168, 146],
        )
        m.fire_quark_laser()
        for _ in range(30):
            m.update(0, 0)
        self.assertEqual(
            [i for i, h in enumerate(m.shield.height) if not h], list(range(93, 98))
        )
        self.assertIsNone(m.laser)
        m.fire_quark_laser()
        for _ in range(30):
            m.update(0, 0)
        self.assertLess(m.laser.y, 168)
        m.spawn()
        self.assertEqual(m.shield.height.count(0), 5)

    def test_red_trim_is_not_the_reactor(self):
        h = self.m.hull
        for i in range(64):
            if 28 <= i < 42:
                continue
            for row in range(6):
                self.assertFalse(h.strike(63 - i)[1])

    def test_falling_piece_can_kill_and_ship_pauses(self):
        m = self.m
        x, y, _ = next(m.sprite(0x2228, m.player_x - 6, m.player_y + 8))
        m.fragments.append(Fragment(x << 8, (319 - y) << 6, 0, 0, [(0, -1, 1)]))
        self.assertTrue(m.update(0, 0)["player_hit"])
        for _ in range(80):
            m.update(0, 0)
        self.assertEqual(m.hull.ticks, 1)

    def test_fireball_growth(self):
        m = self.m
        ball = Fireball(m.hull, m)
        self.assertEqual(ball.image, 0x2401)
        for _ in range(29):
            ball.step()
        self.assertEqual((ball.image, ball.vd), (0xA880, -164))
        for _ in range(18):
            ball.step()
        self.assertEqual((ball.image, ball.vd), (0xA89D, -164))

    def test_escort_rank(self):
        m = FlagShipMission(GorfROM(), 1)
        self.assertEqual(len(self.m.escorts), 0)
        m.update(0, 0)
        self.assertEqual([e.side - m.hull.side for e in m.escorts], [0, 54 << 8])

    def test_from_warp_into_next_rank(self):
        app = GorfArcadeApp(GorfROM())
        app.handle_keydown(pygame.K_5)
        app.handle_keydown(pygame.K_1)
        p = app.session.current_player
        p.mission = 4
        p.mission_counter = 3
        app.start_mission_instance()
        app.trigger_mission_clear()
        keys = defaultdict(int)
        for _ in range(app.session.phase_timer):
            app.update(keys)
        m = app.current_mission
        m.rng.seed(8)
        before = p.lives
        deaths = 0
        screen = pygame.Surface((204, 320))
        for i in range(3000):
            keys[pygame.K_UP] = i > 150
            if i > 24 and not m.laser and not m.final:
                app.handle_keydown(pygame.K_SPACE)
            alive = m.player_alive
            app.update(keys)
            deaths += int(alive and not m.player_alive)
            if i % 60 == 0:
                app.render(screen)
            if app.current_mission is not m:
                break
        self.assertTrue(m.final)
        self.assertEqual(deaths, 1)
        self.assertEqual(p.lives, before - deaths + 1)
        self.assertEqual((p.mission, p.mission_counter, p.skill_factor), (1, 5, 1))
        self.assertEqual(app.session.phase, GamePhase.PLAYING)
        self.assertIsInstance(app.current_mission, AstroBattlesMission)
