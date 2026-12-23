# Gorf sound and speech

## Playing and listening

Sound starts with the game. Move the joystick before inserting a coin to hear the attract prompt. Press 5 and wait a couple of seconds for the credit prompt, then press 1. F5 pauses the mixer, F9 mutes it and F3 stops all sounds and clears the speech queue. If the sound device cannot open, the game runs silently.

The launcher accepts `--no-speech`, `--no-effects`, `--mute` and `--infinite-lives` in any combination. Mute can be reversed with F9. The two disable switches last for that session.

Run these commands from the Gorf directory to inspect the bank independently.

```sh
python tools/listen.py --list
python tools/listen.py captain
python tools/listen.py player_shot
python tools/listen.py speech
python tools/listen.py effects
```

The catalogue in assets/audio/index.csv lists every recording. English speech uses the original record address in each filename. For example, voice_1185.ogg plus voice_126b.ogg says “Space Captain”. The game plays the 48 kHz mono Vorbis files directly. It needs neither the arcade program nor the SC-01 data to run.

## Where the audio came from

The external Program 2 disassembly used during development contains the English speech map, sound map, Lua browsers and the 512-byte SC-01 device data. MAME 0.276 ran the parent program with that device data. Both capture passes recorded WAV through MAME's mixer. The shipped game contains only the converted clips and extracted graphics.

The speech pass queues a pointer through TALKIN and TALKOUT at $D125 and $D127. Gorf's PHONE interrupt sends phonemes, including the upper inflection bits. The script leaves a 400 ms tail after the final byte is accepted. The CPU idle loop reads port $10 so the watchdog stays serviced during long recordings. The sound pass uses the supplied browser's native launchers and score interpreter. The twenty events use twenty-four distinct score entry points. Five events use both processors. They are captured together to preserve their relative timing.

| Trigger | Program reference | Playback |
|---|---|---|
| Attract movement and coin | $139E, $136D, SPKCOIN | Joystick tone and delayed line, credit tone and ready prompt |
| Turn introduction | TURNINTRO, SPEAKSTART | Ten choices without immediate repetition, four with rank suffixes |
| Fire, collisions and losing a base | $2AEF, $32BC, $26F8, HITYAK, LBYAK | Quark laser, settled and flying hits, explosion and an insult or last-base phrase |
| Mission change and dive | $2792, $27D1 | Takeoff and attack effects |
| Astro Battles | $8936, $812E | Large invader during delivery, then continuous thump |
| Laser Attack and Galaxians | $9059, $97BE | Beam and sortie launches |
| Space Warp | $9FF1, $9F5A, $9F7C | Entry, ship spiral and fireblast |
| Flag Ship | $AB80, $AA1F, $AA9F, $AAD3, $AA6C | Arrival, engine, fireball, broken hull and final explosion |

The Flag Ship ending is a useful example of reading the threaded words. At $B0AB the code requests four random choices. The array at $AFCE contains $1237, $A985, $A9A8 and $A9C1. It selects one opening line. The following words conditionally queue $1298, append $1185 and select the next rank from $1326, capped at Space Avenger.

## Capture again if needed

Use an empty working directory for each recording pass. The commands below assume MAME can already run the English parent Gorf set with speech on, and that the scripts are in the working directory or given full paths. Existing filenames can be replaced by MAME. Leave sound enabled and omit the global WAV recording switch. Each script exits after the batch.

```sh
mame gorf -window -skip_gameinfo -samplerate 48000 -autoboot_delay 0 -autoboot_script capture_speech.lua
python prepare_effects.py gorf_sound_browser.lua capture_effects.lua
mame gorf -window -skip_gameinfo -samplerate 48000 -autoboot_delay 0 -autoboot_script capture_effects.lua
```

The optional effects preparation step uses the external disassembly's tools/Lua/gorf_sound_browser.lua version 0.5.5 (not included). It writes a new script, leaving the original intact. For either pass, the optional `-nothrottle` switch can speed up capture. Run `python tools/import_audio.py path/to/speech path/to/effects` from the game directory to replace matching OGG files. The conversion requires FFmpeg with libvorbis, removes outer silence, filters DC and applies gain. Only the conversion step requires FFmpeg.

## Limits

The captures reproduce MAME's sound. No live chip simulation runs in Python. Continuous scores use finite recordings, with looping for sustained backgrounds and a fresh start for new attacks. The runtime gives the primary, secondary, combined and voice recordings their own mixer channels. Individual chip priority, interruption and random noise phase are approximate. A new speech event replaces stale speech. Effects briefly drop in volume during speech for clarity. The timing of the prompts, relative volumes and sample boundaries are listening adjustments. They have not been verified against a physical cabinet.


## Stage 07B • Takeoff

Laser Attack ($91A1), Galaxians ($9CDD) and Space Warp ($A5ED) all call $3405. On the normal completion branch, $34F7 calls $2792, combining the secondary score at $2758 with the primary score at $271E. PZIP ($270C) is a separate call from $32E1. The next literal at $34F9 is $30, giving 48 timer ticks in $32E9. The loop continues to service $32BC while the effect plays. The exit then uses $3728 to fade the colours. Space Warp also waits eight ticks through $A5F5 before that fade.

The old Python build waited for score graphics to disappear before starting takeoff and stopped the sound 20 ticks later. The new build lets those graphics finish during the sound. Space Warp retains the last launch cooldown. The complete 4.57 second capture remains available for the other transitions.

| Outgoing mission | Last score change in AVI | Fade begins | Next mission label first visible | Python takeoff ticks |
|---|---:|---:|---:|---:|
| Laser Attack | 4732 | 4781 | 4825 | 90 |
| Galaxians | 7266 | 7316 | 7351 | 82 |
| Space Warp | 9724 | 9800 | 9837 | 92 |

Frames are zero-based in the supplied playthrough. The first visible label follows the start of the next mission by a few ticks. The duration includes estimated foreground time, the fade and the intervening dark screen. These estimates use one recorded run. Two-player handoffs use the same sound window. The simultaneous death path is separate.

Run `python -m unittest discover -s tests -p test_departures.py` to exercise final shots, check burst animation and confirm the sound stays active until handoff.
