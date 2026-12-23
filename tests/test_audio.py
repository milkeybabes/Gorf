"""Verify the packaged recordings using SDL's silent output device."""

import os
import sys
import unittest
from array import array
from pathlib import Path
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game"))
import pygame
from cabinet_audio import CabinetAudio, LANES, START, LOSS, VOICES, rank_words
from gorf_game import GorfArcadeApp
from rom_loader import GorfROM


class AudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = os.environ.get("SDL_AUDIODRIVER")
        os.environ["SDL_AUDIODRIVER"] = "dummy"
        pygame.mixer.quit()

    @classmethod
    def tearDownClass(cls):
        pygame.mixer.quit()
        if cls.old is None:
            os.environ.pop("SDL_AUDIODRIVER", None)
        else:
            os.environ["SDL_AUDIODRIVER"] = cls.old

    def setUp(self):
        self.audio = CabinetAudio()
        self.audio.rng.seed(0)
        self.app = GorfArcadeApp(GorfROM(), self.audio)

    def tearDown(self):
        self.audio.stop()

    def test_all_captures_decode(self):
        self.assertEqual((len(LANES), len(VOICES), len(self.audio.clips)), (20, 36, 56))
        for name, sound in self.audio.clips.items():
            samples = array("h", sound.get_raw())
            self.assertGreater(sound.get_length(), 0.15, name)
            self.assertGreater(max(samples), 100, name)
            self.assertLess(max(samples), 32767, name)
            self.assertGreater(min(samples), -32768, name)

    def test_all_lanes(self):
        for name, selector in LANES.items():
            self.audio.stop()
            self.audio.effect(name)
            self.assertIs(
                self.audio.channels[selector].get_sound(), self.audio.clips[name]
            )

    def test_selectors(self):
        for table in (START, LOSS):
            prev = None
            for _ in range(50):
                self.audio.select(table, 2)
                self.assertNotEqual(prev, self.audio.last[table])
                prev = self.audio.last[table]
        self.assertEqual(rank_words(99), (0x1185, 0x128D))
        self.audio.lost(1, True)
        self.assertEqual(list(self.audio.words)[1:3], [0x1185, 0x126B])
        self.audio.finale(0)
        self.assertEqual(list(self.audio.words)[1:], [0x1298, 0x1185, 0x126B])
        self.audio.finale(5)
        self.assertNotIn(0x1298, self.audio.words)

    def test_coin_launch_fire_pause_reset(self):
        a = self.app
        channels = self.audio.channels
        a.handle_keydown(pygame.K_5)
        self.assertIs(channels[1].get_sound(), self.audio.clips["cnsd"])
        a.handle_keydown(pygame.K_1)
        self.assertTrue(channels[3].get_busy())
        for _ in range(150):
            a.update(defaultdict(int))
        self.assertIs(channels[1].get_sound(), self.audio.clips["large_invader"])
        a.handle_keydown(pygame.K_SPACE)
        self.assertIs(channels[0].get_sound(), self.audio.clips["player_shot"])
        a.handle_keydown(pygame.K_F5)
        self.assertTrue(self.audio.paused)
        a.handle_keydown(pygame.K_F9)
        self.assertTrue(all(c.get_volume() == 0 for c in channels))
        a.handle_keydown(pygame.K_F3)
        self.assertFalse(any(c.get_busy() for c in channels))
        self.assertFalse(self.audio.words)
        self.assertFalse(self.audio.paused)

    def test_missions(self):
        a = self.app
        a.handle_keydown(pygame.K_5)
        a.handle_keydown(pygame.K_1)
        history = set()
        play = self.audio.effect

        def record(name):
            history.add(name)
            play(name)

        self.audio.effect = record
        a.infinite_lives = True
        for mission in range(1, 6):
            for _ in range(1200):
                a.update(defaultdict(int))
                if a.session.phase.name == "PLAYING":
                    break
            self.assertEqual(a.session.current_player.mission, mission)
            a.current_mission.rng.seed(5)
            for _ in range(420):
                a.update(defaultdict(int))
            for _ in range(500):
                if a.session.phase.name == "PLAYING":
                    break
                a.update(defaultdict(int))
            a.handle_keydown(pygame.K_F6)
        expected = {
            "invader_thump",
            "laser_shot",
            "galaxian_attack",
            "ship_spiral",
            "fireblast",
            "star_spiral",
            "fireball",
            "background_ship",
            "black_hole",
            "player_explosion",
            "takeoff",
        }
        self.assertFalse(expected - history, expected - history)
