"""
test_gorf.py - Automated Verification Suite for All 5 Gorf Missions
===================================================================
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game"))
import unittest

from mission1_astro import AstroBattlesMission
from mission2_laser import LaserAttackMission
from mission3_galaxians import GalaxiansMission
from mission4_warp import SpaceWarpMission
from mission5_flagship import FlagShipMission
from rom_loader import GorfROM
from terse_engine import GorfSession


class TestGorfAll5Missions(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.rom = GorfROM()
        assert cls.rom.loaded

    def test_full_5_mission_rank_cycle(self) -> None:
        sess = GorfSession()
        sess.insert_coin()
        self.assertTrue(sess.start_game(1))
        p = sess.current_player
        self.assertEqual(p.mission, 1)
        self.assertEqual(p.rank_name, "SPACE CADET")

        # Missions 1 -> 2 -> 3 -> 4 -> 5 (no promotion yet)
        for expected_next in (2, 3, 4, 5):
            promoted = p.advance_mission(max_playable_mission=5)
            self.assertFalse(promoted)
            self.assertEqual(p.mission, expected_next)

        # Clearing Mission 5 wraps to Mission 1 and promotes to SPACE CAPTAIN!
        promoted = p.advance_mission(max_playable_mission=5)
        self.assertTrue(promoted)
        self.assertEqual(p.mission, 1)
        self.assertEqual(p.rank_name, "SPACE CAPTAIN")

    def test_mission2_laser_attack_runs(self) -> None:
        m = LaserAttackMission(self.rom, skill_factor=0, sfx=None)
        self.assertEqual(m.enemies_left, 10)
        m.fire_quark_laser()
        for _ in range(10):
            m.update(0, 0)
        self.assertTrue(m.player_alive)

    def test_mission3_galaxians_runs(self) -> None:
        m = GalaxiansMission(self.rom, skill_factor=0, sfx=None)
        self.assertEqual(m.enemies_left, 24)
        for _ in range(15):
            m.update(0, 0)
        self.assertTrue(m.player_alive)

    def test_mission4_space_warp_spawns_and_spirals(self) -> None:
        m = SpaceWarpMission(self.rom, skill_factor=0, sfx=None)
        for _ in range(30):
            m.update(0, 0)
        self.assertIsNone(m.attacker)
        for _ in range(50):
            m.update(0, 0)
        self.assertIsNotNone(m.attacker)
        self.assertEqual(m.remaining, 11)

    def test_mission5_flagship_core_destruction(self) -> None:
        m = FlagShipMission(self.rom, skill_factor=0, sfx=None)
        # Expose the red centre of column 35 by removing two lower strips.
        column = 63 - 35
        for _ in range(2):
            piece, core = m.hull.strike(column)
            self.assertIsNotNone(piece)
            self.assertFalse(core)
        m.fire_quark_laser()
        m.laser.x = m.hull.x + column
        m.laser.y = m.hull.bottom - 7
        ev = m.update(0, 0)
        self.assertIsNotNone(m.final)
        self.assertEqual(ev["points"], 20)
        self.assertFalse(ev["cleared"])
        for _ in range(8):
            ev = m.update(0, 0)
        self.assertEqual(ev["points"], 1000)
        self.assertFalse(ev["cleared"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
