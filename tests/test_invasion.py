"""Exercise the bottom edge through normal formation traversal and cabinet updates."""
import sys
import unittest
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game"))
import pygame
from gorf_game import GorfArcadeApp, GamePhase
from mission1_astro import Bomb
from mission2_laser import LaserAttackMission
from rom_loader import GorfROM


class InvasionTests(unittest.TestCase):
    def start(self, lives=3, players=1):
        self.app = GorfArcadeApp(GorfROM())
        self.keys = defaultdict(int)
        for _ in range(players):
            self.app.handle_keydown(pygame.K_5)
        self.app.handle_keydown(pygame.K_1 if players == 1 else pygame.K_2)
        self.session = self.app.session
        self.session.current_player.lives = lives
        self.m = self.app.current_mission
        self.m.rng.seed(91)
        # Keep bombs out of the way while testing a formation reaching the floor.
        self.m.fire_timer = 100000
        self.tick(400)
        self.assertEqual(len(self.m.live),24)

    def tick(self,count=1):
        for _ in range(count):
            self.app.update(self.keys)

    def descend(self, first=1):
        m = self.m
        m.live = {i for i in m.live if (i & 7)>=first}
        reached = set()
        for _ in range(15000):
            if self.session.phase != GamePhase.PLAYING:
                break
            reached.update(m.positions[i][1] for i in m.live if (i&7)==first)
            self.tick()
        self.assertIn(312,reached)
        self.assertEqual(max(reached),312)
        self.assertEqual(m.rack_depth,-4*(first+1))
        self.assertTrue(m.invasion)
        self.assertEqual(self.session.phase,GamePhase.PLAYER_DYING)
        self.tick(self.session.phase_timer)

    def test_bottom_then_laser_attack(self):
        for first in (1,2,3):
            with self.subTest(first=first):
                self.start()
                self.descend(first)
                p=self.session.current_player
                self.assertEqual((p.lives,p.mission,p.mission_counter,p.score),(2,2,1,0))
                self.assertFalse(self.app.saved)
                self.tick(self.session.phase_timer)
                self.assertEqual(self.session.phase,GamePhase.PLAYING)
                self.assertIsInstance(self.app.current_mission,LaserAttackMission)

    def test_last_base(self):
        self.start(lives=1)
        self.descend()
        self.assertEqual(self.session.phase,GamePhase.GAME_OVER)
        self.assertEqual(self.session.current_player.lives,0)
        self.assertEqual(self.session.current_player.mission,1)

    def test_turn_change(self):
        self.start(players=2)
        self.descend()
        self.assertEqual(self.session.active_player_idx,1)
        self.assertEqual([(p.lives,p.mission) for p in self.session.players],[(2,2),(3,1)])

    def test_bomb_before_and_after_warning(self):
        for depth in (12,8):
            with self.subTest(depth=depth):
                self.start()
                for _ in range(10000):
                    if self.m.rack_depth == depth:
                        break
                    self.tick()
                self.assertEqual(self.m.rack_depth,depth)
                self.assertTrue(self.m.player_alive)
                self.assertEqual(self.m.end_on_death,depth==8)
                self.m.bombs.append(Bomb(self.m.player_x-1,self.m.player_y-6,0))
                self.tick()
                self.assertEqual(self.session.phase,GamePhase.PLAYER_DYING)
                self.tick(self.session.phase_timer)
                self.assertEqual(self.session.current_player.lives,2)
                self.assertEqual(self.session.current_player.mission,2 if depth==8 else 1)
