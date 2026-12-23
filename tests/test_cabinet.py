"""Credit decisions, session records, demo interruption and joint mission rounds."""

from collections import defaultdict
from pathlib import Path
import sys
import unittest
import pygame

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game"))
from gorf_game import GorfArcadeApp, GorfROM, GorfSession, GamePhase
from cabinet import MISSIONS


class CabinetTests(unittest.TestCase):
    def setUp(self):
        self.app = GorfArcadeApp(GorfROM())
        self.s = self.app.session
        self.screen = pygame.Surface((204, 320))
        self.keys = defaultdict(int)

    def tick(self, count):
        for _ in range(count):
            self.app.update(self.keys)
        self.app.render(self.screen)

    def start(self):
        for key in [pygame.K_5, pygame.K_5, pygame.K_2]:
            self.app.handle_keydown(key)
        self.tick(150)

    def test_credits(self):
        for credits, n, ships, rest in [
            (1, 1, 3, 0),
            (2, 1, 6, 0),
            (3, 1, 6, 1),
            (2, 2, 3, 0),
            (3, 2, 3, 1),
            (4, 2, 6, 0),
            (5, 2, 6, 1),
        ]:
            s = GorfSession(credits=credits)
            self.assertTrue(s.start_game(n))
            self.assertEqual([p.lives for p in s.players], [ships] * n)
            self.assertEqual(s.credits, rest)
        s = GorfSession(credits=1)
        self.assertFalse(s.start_game(2))
        self.assertEqual(s.credits, 1)

    def test_joint_rounds(self):
        self.start()
        for n in range(1, 6):
            for i in range(2):
                self.assertIsInstance(self.app.current_mission, MISSIONS[n])
                self.assertEqual(self.s.active_player_idx, i)
                self.s.record_score(100 * (i + 1))
                self.app.handle_keydown(pygame.K_F6)
                self.tick((20, 90, 82, 92, 20)[n - 1])
                self.assertEqual(self.s.phase, GamePhase.MISSION_INTRO)
                self.tick(150)
        self.assertEqual(
            [(p.skill_factor, p.mission, p.lives, p.score) for p in self.s.players],
            [(1, 1, 4, 500), (1, 1, 4, 1000)],
        )

    def death(self):
        self.s.phase = GamePhase.PLAYER_DYING
        self.s.phase_timer = 1
        self.tick(1)

    def test_death_and_records(self):
        self.start()
        old = self.app.current_mission
        self.s.record_score(230)
        self.death()
        self.assertIs(self.app.current_mission, old)
        self.assertEqual(self.s.active_player_idx, 0)
        self.death()
        self.death()
        self.assertEqual(self.s.phase, GamePhase.TURN_OVER)
        self.tick(100)
        self.tick(150)
        self.assertEqual(self.s.active_player_idx, 1)
        self.s.record_score(410)
        self.assertEqual(self.s.high_score, 0)
        for _ in range(3):
            self.death()
        self.assertEqual(self.s.phase, GamePhase.GAME_OVER)
        self.tick(180)
        self.assertEqual(self.s.phase, GamePhase.RECORDS)
        self.assertEqual(self.s.boards[3], [410, 230, 0, 0, 0])
        self.assertEqual(self.s.badges, {0: 2, 1: 1})
        self.tick(450)
        self.assertEqual(self.s.phase, GamePhase.ATTRACT)
        self.app.handle_keydown(pygame.K_F3)
        self.assertEqual(self.s.high_score, 410)

    def test_six_ship_ties_and_cutoff(self):
        self.s.credits = 4
        self.s.start_game(2)
        self.s.boards[6] = [500, 400, 300, 200, 100]
        self.s.players[0].score = 400
        self.s.players[1].score = 200
        self.s.rank_scores()
        self.assertEqual(self.s.boards[6], [500, 400, 400, 300, 200])
        self.assertEqual(self.s.badges, {2: 1})
        self.assertFalse(any(self.s.boards[3]))

    def test_attract_and_coin(self):
        seen = set()
        for _ in range(2844):
            self.app.update(self.keys)
            n = self.app.cabinet.number
            if n and n not in seen:
                self.app.render(self.screen)
                seen.add(n)
        self.assertEqual(seen, set(MISSIONS))
        self.assertEqual(self.app.cabinet.tick, 0)
        self.assertEqual(self.s.current_player.score, 0)
        self.tick(1310)
        self.assertTrue(self.app.sfx.demo)
        self.app.handle_keydown(pygame.K_F5)
        self.tick(15)
        self.assertEqual(self.app.cabinet.tick, 1310)
        self.app.handle_keydown(pygame.K_F5)
        self.app.handle_keydown(pygame.K_5)
        self.tick(20)
        self.assertFalse(self.app.sfx.demo)
        self.assertIsNone(self.app.cabinet.demo)
        self.app.handle_keydown(pygame.K_1)
        self.assertEqual(self.s.phase, GamePhase.PLAYING)
        self.assertTrue(self.app.current_mission.building)
