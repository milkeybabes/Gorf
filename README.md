# Gorf • Native Python edition

Play all five missions of Midway’s 1981 arcade game in Python with pygame-ce. The game includes the attract sequence, alternating two-player turns, six ranks and the English robot taunts. The graphics and audio are bundled. No emulator or external ROM set is needed to play.

![Game screens from left to right showing Astro Battles, Laser Attack, Galaxians, Space Warp and Flag Ship](docs/missions.png)

## Quick start

**Windows** — Install Python 3.10 or newer, extract the whole folder and double-click `run_gorf.bat`. The launcher tries to install pygame-ce if pygame is missing.

**macOS or Linux** — Open a terminal in the extracted folder and run these commands.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

Press **5** to insert a coin, then **1** to start. Leave the game running without credits to see the attract sequence. Try moving the stick with the arrow keys while Gorf is waiting for a coin.

| Key | Action |
|---|---|
| 5 | Insert coin |
| 1 / 2 | Start one or two players |
| Arrow keys or WASD | Move |
| Ctrl, Space or Z | Fire. Press again to recall the shot and fire a new one |
| F3 / F5 | Reset / pause |
| F6 | Skip the current mission during play |
| F9 | Toggle sound |
| F11 / F12 | Toggle fullscreen / save a PNG in `screenshots/` |
| Esc | Quit |

For practice, run `python run.py --infinite-lives`. You can also combine `--mute`, `--no-speech` and `--no-effects`. The Windows launcher accepts the same options.

## Credits and turns

| Credits available | Press 1 | Press 2 |
|---|---|---|
| 1 | 3 ships | Another credit required |
| 2 or 3 | 6 ships | 3 ships each |
| 4 or more | 6 ships | 6 ships each |

Unused credits carry over. In a two-player game, losing a ship usually leaves you in control. The other player takes over when you finish the mission or run out of ships. Both players face Astro Battles before either moves on to Laser Attack.

The game keeps separate top-five tables for three-ship and six-ship starts. Qualifying scores appear automatically with player numbers. F3 keeps credits and records. Closing the game clears both.

## Two details worth watching

**The sparkling shield.** In Astro Battles, watch the shield shimmer while the ship stays solid. The arcade hardware varies the brightness of one colour index as the screen is drawn. [The video code](game/video.py) reproduces that effect. [The shield code](game/mission1_astro.py) stores a height for each column, so a dark speck can still stop a bomb. A hole blasted through the shield lets it pass.

**The last shot.** At the end of Laser Attack, watch the points appear while the takeoff sound is already playing. The original program waits 48 timer ticks while it continues drawing the explosion and score. The fade follows. [The audio notes](docs/AUDIO.md) trace the calls and timing for all three middle missions.

## Exploring the code

Start with [the game loop](game/gorf_game.py) and [the cabinet rules](game/terse_engine.py). Each mission has its own module under `game/`. The [source notes](docs/FIDELITY.md) link the Python routines to the original program and describe the checks against MAME. Timing, random choices and some collision and display effects remain approximate.

Run `python -m unittest discover -s tests` from the project root. The scripts in `tools/` are optional development utilities.

## Credits and assets

This independent project draws on the original Gorf program, its disassembly and MAME reference runs. The package includes extracted graphics and 56 Ogg recordings captured through MAME. The original game and assets belong to their respective rights holders. No redistribution licence for those assets is included.
