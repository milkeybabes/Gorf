import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game"))
import unittest
from collections import defaultdict
import pygame
from gorf_game import GorfArcadeApp, GamePhase
from mission1_astro import AstroBattlesMission, Bomb, Field
from rom_loader import GorfROM
from flights import Flight, PATHS


class TestAstro(unittest.TestCase):
    def setUp(self):
        self.rom = GorfROM()
        self.m = AstroBattlesMission(self.rom)
        self.m.rng.seed(0)

    def test_coordinates_and_stops(self):
        m = self.m
        self.assertEqual((m.player_x, m.player_y), (93, 288))
        for _ in range(4):
            m.update(1, -1)
        self.assertEqual((m.player_x, m.player_y), (97, 285))
        for _ in range(120):
            m.update(1, -1)
        self.assertEqual((m.player_x, m.player_y), (182, 264))
        for _ in range(200):
            m.update(-1, 1)
        self.assertEqual((m.player_x, m.player_y), (11, 292))
        self.assertEqual(m.rack_depth, 36)
        self.assertEqual(set(y for x, y in m.positions.values()), {120, 136, 152})
        self.assertEqual(len(m.live), 24)

    def test_refire(self):
        m = self.m
        for _ in range(230):
            m.update(0, 0)
        m.fire_quark_laser()
        self.assertEqual((m.laser.x, m.laser.y), (94, 270))
        for _ in range(8):
            m.update(1, 0)
        self.assertEqual(m.laser.y, 238)
        m.fire_quark_laser()
        self.assertEqual((m.laser.x, m.laser.y), (102, 270))
        self.assertEqual(m.shield.timer, 12)
        for _ in range(12):
            m.update(0, 0)
        self.assertEqual(m.shield.timer, 0)
        self.assertTrue(all(m.shield.height))

    def test_bomb_damage(self):
        field = Field()
        self.assertEqual(field.height[95:97], [99, 99])
        b = Bomb(95, 216, 0)
        field.timer = 1
        self.assertFalse(field.hit(b))
        field.timer = 0
        self.assertTrue(field.hit(b))
        self.assertEqual(field.height.count(0), 5)
        self.assertFalse(field.hit(b))

    def test_flights(self):
        for path in set(PATHS) | {0x8649}:
            f = Flight(path)
            ticks = 0
            while f.step():
                ticks += 1
                self.assertIn(f.image, self.m.masks)
                self.assertLess(ticks, 300)
            self.assertGreaterEqual(ticks, 110)

    def test_two_players_and_pause(self):
        app = GorfArcadeApp(self.rom)
        keys = defaultdict(int)
        for k in [pygame.K_5, pygame.K_5, pygame.K_2]:
            app.handle_keydown(k)
        for _ in range(400):
            app.update(keys)
        m = app.current_mission
        app.handle_keydown(pygame.K_F5)
        t = m.age
        app.update(keys)
        self.assertEqual(t, m.age)
        app.handle_keydown(pygame.K_F5)
        for _ in range(2):
            app.session.phase = GamePhase.PLAYER_DYING
            app.session.phase_timer = 1
            app.update(keys)
        self.assertIs(app.current_mission, m)
        self.assertEqual(m.invaders_left, 24)

    def test_render_all(self):
        app = GorfArcadeApp(self.rom)
        screen = pygame.Surface((204, 320))
        keys = defaultdict(int)
        app.handle_keydown(pygame.K_5)
        app.handle_keydown(pygame.K_1)
        for i in range(1, 6):
            while app.session.phase != GamePhase.PLAYING:
                app.update(keys)
            self.assertEqual(app.session.current_player.mission, i)
            app.handle_keydown(pygame.K_SPACE)
            for _ in range(25):
                app.update(keys)
                app.render(screen)
            app.handle_keydown(pygame.K_F6)
        self.assertEqual(app.session.current_player.skill_factor, 1)

    def test_clear_by_controls_only(self):
        m = self.m

        score = 0
        for t in range(5000):
            dx = 0
            if m.live:
                targets = []
                for i in m.live:
                    x, y = m.positions[i]
                    steps = max(0, (m.player_y - 25 - y) // 4)
                    speed = min(1, 2.5 / len(m.live))
                    x += m.step * int(speed * steps)
                    target = x + 4
                    targets.append((abs(target - m.player_x), target))
                _, x = min(targets)
                dx = (x > m.player_x) - (x < m.player_x)
                if not m.laser and abs(x - m.player_x) <= 2:
                    m.fire_quark_laser()
            ev = m.update(dx, -1)
            score += ev["points"]
            if ev["player_hit"] or ev["cleared"]:
                break
        self.assertTrue(ev["cleared"])
        self.assertFalse(ev["player_hit"])
        self.assertGreaterEqual(score, 1200)


class VideoTests(unittest.TestCase):
    def test_capture(self):
        from video import rgb, SKY, GROUND, phase, intensity

        self.assertEqual(
            [rgb(c) for c in SKY],
            [(0, 151, 255), (255, 141, 0), (0, 245, 0), (255, 0, 10)],
        )
        self.assertEqual(rgb(GROUND[2]), (255, 33, 0))
        self.assertEqual(
            [intensity(phase(1439), x, 217) for x in range(92, 100)],
            [2, 9, 7, 11, 8, 1, 0, 8],
        )
        self.assertEqual(Field().height[0], 62)

    def test_sparkle_and_pause(self):
        from video import SKY, rgb

        m = AstroBattlesMission(GorfROM())
        m.building = False

        def raster(n):
            s = pygame.Surface((204, 320))
            s.fill(rgb(SKY[0]))
            m.render(s, n)
            return pygame.image.tobytes(s, "RGB")

        a = raster(1439)
        self.assertEqual(a, raster(1439))
        self.assertNotEqual(a, raster(1440))
        self.assertEqual(m.age, 0)
