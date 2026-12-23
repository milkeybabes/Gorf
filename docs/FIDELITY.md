# Gorf mechanics and verification notes

The addresses below refer to the English parent program. Stage numbers in the headings identify development builds. The game has five missions.

The disassembly covers the ROM address space. Many game records still look like Z80 instructions because the original mixes native code, threaded TERSE words and short action lists. The references below use addresses in the reference gorf-a through gorf-h parent set. The four upper banks begin at $8000. The runtime uses Python functions and extracted graphics and audio.

## Following a shot

1. The action at $333D selects $1EE2. Movement at $1E54 reads the stick through $061F. The player vector at $D96B contains two fixed-point positions. Depth advances in units of 1/64 pixel and the lateral axis in units of 1/256 pixel. $3304 selects $0030 and $0100 for the first rank, then $0036 and $0120. The first-rank diagonal therefore moves four pixels across and three up in four updates.
2. Astro's $8424 list supplies depth limits $05–$0C and lateral limits $05–$B0. The projected centre starts at (93, 288). Flag Ship allows depth $05–$1F ($B153). Space Warp uses $05–$1C for depth ($A49B).
3. $2ABE checks the trigger edge. $2A7F creates a shot and $2AB7 repositions the active one. $2A56 adds $0500 in depth and $0700 laterally. The pattern at $2401 is one pixel wide and twelve tall after rotation. $2A10 increments the depth high byte and retires the shot at $47.
4. $2A51 follows the mission hook at $D942. In Astro it reaches $840E, which checks $DD9C, clears the active field and loads $14 into $D0A3. $19E3 counts down and $37D7 restores the field. Refiring while it is absent does not restart the timer.
5. $37B5 generates opposite halves from $6400 with a changing delta of −2. $3745 toggles the surviving lines. $3806 looks at three lines near the bomb and clears five. A player's shot does not excavate a crater.

## Formation and scoring

| Parent addresses | Stage 01 implementation |
|---|---|
| $879F, $8781, $8334 | 24 occupants. The $0E mask selects slots 1, 2 and 3 per column. A slot is column × 8 + row. Columns are 16 pixels apart. Initial depth comes from the five-entry rank table. |
| $85E0–$872D, $1DAC | Bouncing flight, two other bonus craft paths and 16-way selection. Acceleration is added before velocity is applied. |
| $8936, $88BA, $8876, $30B5 | Alternating delivery order and two-part arrival. The final adjustment snaps to the target column and closes the remaining vertical gap. |
| $2FED, $2FA4, $83C6 | Visit occupied slots progressively. After a traversal, advance two pixels or turn and descend 16 pixels. Empty outside columns extend travel. |
| $852A, $84F5 | Choose a column by a random nibble or player displacement and fire from its lowest live row. The initial cooldown depends on survivors and a random component. |
| $8484, $3237, $32BC, $3185, $1895 | A settled invader scores 50. Flying objects use their low three identifier bits to select packed decimal scores. |
| $B561 | First promotion can award an extra base to surviving players. The build assumes that switch is enabled and removes the inherited 10,000-point bonus. |

## Verification and limits

The development checks inspected parent bytes and sampled live vectors with a temporary Z80 diagnostic harness. That harness approximated interrupts and omitted the pattern board. Its timings are unsuitable for measuring arcade frame parity and it is absent from the game. The Python tests exercise movement, shot recall, field regeneration, bomb holes, all paths, pause, turn retention, rank progression, rendering and a seeded first-wave clear driven through movement and fire. They establish internal behaviour only.

1. **Timing and drawing.** The 60 Hz update and average 2.5 occupied visits per tick are provisional. The original spends foreground time drawing and services vectors on raster interrupts. Compare rack traversals, the last invader and formation delivery with a board trace before tuning. Sprite masks approximate the hardware intercept latch. Exact XOR erasure, shifted overlaps, simultaneous hits, explosions, the opening robot after a hit and the exact death transition timing need work.
2. **Randomness.** Python random draws replace refresh-register samples. Cooldown changes with the hardware hardness counter, object pool exhaustion and launch arbitration remain open. Bomb animation and shield-edge clipping need comparison.
3. **Cabinet flow.** The Stage 07A notes below supersede the early turn and high-score assumptions.
4. **Mission five.** The new hull, shots and finale are described below.
5. **Sound.** See [the audio guide](AUDIO.md) for the 20 effect events and 36 English speech fragments.

## Stage 01B • sparkle and colour

The upright Astro playfield switches palette at y = 216. The parent program selects $0D on port $09 and loads the eight colour registers from $8771. In the upright view, the upper bank is DB 65 A4 4A and the lower bank DB 65 53 07. Routine $369C reads port $15 with high bytes 0A, 09, 07 and 05. These set the four latch outputs so only pixel index 3 sparkles. The same bits choose a red hue above the split and grey below it. The ship and sky retain steady colours.

The raster clock continues across frames. Each frame advances 455 × 262 clocks through a 131071-step sequence. The star mask starts at the same position every frame. The intensity lookup keeps running. See game/video.py and the [MAME Astrocade video implementation](https://github.com/mamedev/mame/blob/master/src/mame/bally/astrocde_v.cpp) and [Gorf latch wiring](https://github.com/mamedev/mame/blob/master/src/mame/bally/astrocde.cpp). The display uses the same colour conversion and taps. Only simulation ticks advance the pattern, so pause also freezes sparkle.

$37B5 writes the two centre entries twice as its pointers cross. Accounting for that overwrite corrects the one-pixel error towards the edges. The terrain comes from the 48 low bits sampled by $8354. The static space palette is shared by the sprite passes in Laser Attack and Galaxians ($90E7 and $9BA0).

### Capture check

In the reference 316 × 352 attract AVI, crop the 204 × 320 game area at (22,16). For zero-based frames 1440–1442 the matching raster phases are 1439–1441. A separate comparison checked all 728 visible field pixels per frame against the Python renderer, with 2184 exact RGB matches. The same colour function matched 496, 494 and 490 occupied red pixels in the bottom invader band. These tests sample occupied reference locations. They do not assert the same game state, damage, timing or motion. Live phase depends on when the game starts.

This replaces the Stage 01 scrolling stars and Astro colours. Later stages below cover attract sequencing, other missions and audio. No video frames are required by the game.

## Stage 01C • Astro Battles invasion

At $83F2 the comparison with 9 sets $D946 when a downward step leaves the rack depth at 8. It stays set. Stage 01B incorrectly killed the player right there. The flag changes the outcome of a subsequent death at $3436.

$2FED processes each occupied slot. $3047 adds the row offset to the rack depth and $3054 checks the sign bit of the result. Zero is still visible, with the sprite occupying lines 312 through 319. A negative result calls $2E67 for the fire base and clears the remaining count at $3062. Empty slots cannot trigger this path.

$3405 checks $D94D. The active player's counter is selected by $27E9 and decremented by $1677 before $3436 examines $D946. With lives left, a death in this late part of the descent ends Astro via $D94F. If the counter reached zero, $D951 blocks progression at $B561. A normal earlier death resumes Astro. The cabinet still uses provisional death and intro timings.

### Diagnostic results

A separate Z80 harness started the reference parent program and set up late-wave RAM states at rack depth 12. Raster interrupts were approximated and the hardware collision latch was held clear to isolate descent. No life freeze was applied. These checks concern branches and counters only.

| Occupied mask per column | Last visible rack depth | Depth at loss | Life count | Mission |
|---|---:|---:|---|---|
| $0E | −4 | −8 | 3 → 2 | 1 → 2 |
| $0C | −8 | −12 | 3 → 2 | 1 → 2 |
| $08 | −12 | −16 | 3 → 2 | 1 → 2 |
| $0E | −4 | −8 | 1 → 0 | Game over |

A separate injected death flag at depth 12 resumed Astro. At depth 8 with the late flag set, the same death advanced the mission. The Python tests use an actual bomb overlap for these cases. Run them with `python -m unittest discover -s tests -p test_invasion.py`. See Stage 07A for the subsequent two-player trace.

## Stage 02A • Laser Attack

### How the wave works

Read game/laser_flight.py alongside game/mission2_laser.py. The two invisible vectors at $D380 and $D3C0 drive five children each. To project a vector onto the upright screen, take the high byte of its lateral coordinate as the left edge. Subtract the depth divided by 64 from 320 to find the bottom edge. The depth coordinate increases as a ship climbs.

| Source | Python behaviour |
|---|---|
| $89D1, $8A17, $91A7, $91C8 | Remove the field and ground. Move the split down in eight-pixel steps, blank the screen, enable stars and raise the colour registers. See game/mission_display.py. |
| $8CAC–$8E62, $393E | The three fighters sit 16 pixels apart. A Gorf sits above the centre fighter and the laser ship sits below it. |
| $903C, $906D, $8EE4, $1F20 | Each group stops to fire and then chooses a destination. The integer division remainder shifts the starting point. With fewer than four survivors, either group can choose the wider lateral range. |
| $900C, $8F9D | A laser column advances four pixels each tick. The second pass removes it from the top. Once fired, a beam has its own position and lifetime. |
| $8E63, $3C42, $3C48, $3A71 | A shared clock selects one of eight attackers. The mirrored turn lasts 52 ticks. The steering calculation then samples player displacement every 20 ticks. |
| $3BCB, $3BE3, $3A06 | An attacker can make another pass from the top or descend into its moving slot. The late death flag forces the return path. |
| $90DC, $90C3, $3405, $9119 | The base can climb to depth $2000. On a hit, the anchors stop and surviving attackers return before the base comes back. |
| $3185, $3195, $31BF, $2E52 | Eight 100-point targets and two 300-point guns. A hit runs through five burst patterns and displays the value. The base has a separate explosion sequence. |

### Checks and limits

The supplied recording was cropped to 192 × 320 at (22, 16). With the displayed scores set to 1530 and 000000 and the player indicator visible, all 1,456 gold, 263 blue and 162 red pixel positions matched frame 3108, counting from zero. This checks the opening foreground only. Stage 07A starts both tables at zero. The recording goes from 1530 to 2930 during Laser Attack.

The vector test compares a positive launch with the sampled $D400 positions and velocities at ticks 8, 24 and 52. The cabinet tests exercise the wipe, beam death, formation retention, infinite lives, scoring and the handoff to mission 3. Run them with `python -m unittest discover -s tests -p test_laser.py`.

The 189-tick handoff uses the recording to approximate raster waits. The 60 Hz scheduler, initial dive phase, hardness rate after both guns die, return timing, flashing indicator, score display and death timing remain provisional. The collision model uses sprite masks and beam spans. Overlapping pixels can differ from the board's XOR drawing and intercept latch. Python randomness changes the dive order and destinations. See [the Stage 07B measurements](AUDIO.md#stage-07b--takeoff) for the transition into Galaxians. Exact two-player timing remains approximate.

## Stage 03A • Galaxians

### Reading a formation record

Start with the eight column masks at $9BA8. In hexadecimal they are 06, 0E, 1E, 0E, 0E, 1E, 0E, 06. Each set bit denotes a row. For example, column 2 contains rows 1 through 4, so its four slot numbers are 17, 18, 19 and 20. Slot 20 is the left command ship. Keeping its slot number throughout an attack lets the ship find its home when the other ships have moved.

| Row | Ships | Upright top | Settled | Flying |
|---|---:|---:|---:|---:|
| Yellow | 8 | 104 | 50 | 60 |
| Blue | 8 | 88 | 50 | 80 |
| Red | 6 | 72 | 50 | 100 |
| Command | 2 | 52 | 50 | 300 |

The top is the sprite rectangle. The first visible command ship pixel is one line lower. The $94D9 table selects wings from bit 1 of the lateral pixel position. The four rotation tables begin at $9891. The shot callback at $9B53 distinguishes moving vectors from fixed occupants. $32BC awards 50 for the latter and uses the packed decimal table at $3185 for moving targets.

### Following a sortie

1. In game/mission3_galaxians.py, march follows the $2FED traversal. After a pass, $9629 advances the origin two pixels or holds and reverses. $2FA4 expands the travel bounds as outside columns empty. Individual occupants can be two pixels apart in animation phase while the scan passes.
2. $9B21 chooses one of 16 cases. Twelve try the outside columns through $9A8F. Four use $9AC4 and the records at $9A00. For example, the first group uses slots 11, 19 and 20, with the first escort 16 pixels left of the flight centre. Destroyed members drop out. A surviving member already on a sortie blocks another launch of that group.
3. In game/galaxian_flight.py, launch sets signed velocities. The mirrored $3AFF and $3B5A turns share the 52-tick sequence used by Laser Attack. $9838 subtracts the escort offset before computing a heading. The action lists at $98F8, $991F, $9944 and $99C2 specify the steering intervals and calls to the firing routine.
4. $977D calls $96D1 twice, 18 ticks apart. Blue ships have an additional call. $9666 alternates the two halves of a screen byte. A shot travels two pixels down per tick, stepping sideways at most once every two ticks. $976A sets the base depth range to $05–$17.
5. $98F0 tests whether the remaining fleet should enter repeated attack passes. $3B43 and $310A bring a returning ship down into its moving home slot. Death stops new launches and preserves the remaining fleet.

### Validation and limits

The reference was decoded with frame duplication and dropping disabled, at the original 192 × 320 crop starting at (22, 16). The first yellow row at frame 4900 matched all 368 coloured pixels in the row at y = 104–111. The regression suite checks the masks, row heights, edge reversal, group offsets, fixed-point velocity, firing intervals, scores, repeat attacks, death and a full clear with steering and trigger inputs.

The port runs one vector tick per 60 Hz update. The hardware interleaves foreground drawing with timer interrupts. The scheduler currently budgets six occupied slots per five frames and approximates the extra time around the 50, 40 and 30 tick row waits. The origin starts at the first visible two-pixel step. Small differences in wing phase and later row timing remain. Python randomness, projectile placement, mask collisions, the occasional command ship robot, late free flights and death timing still need independent trace checks.

## Stage 04A • Space Warp

The entry from Galaxians now goes straight to the star field, counter and base. Use F6 during each of the first three playable missions to get here. All addresses below refer to the reference parent program.

| Routine | Native implementation |
|---|---|
| $A49B, $A54A, $A5C0 | The base can advance to depth $1C00. Rank one starts with 12 launches and one movement step per service. Later ranks start with 16 and use two steps. |
| $A155, $A2EF, $A322 | Each launch spends a blue dot. An escape spends the same dot as a kill. The next launch waits 16–47 ticks after the active slot is released. |
| $A221, $A0B0, $A126 | Eight sets of initial offsets and shifts drive the flight in warp_flight.py. Depth uses 64 units per pixel and side uses 256. The sideways turn uses the rotated depth before growth. Mirroring reverses only the projected side offset. |
| $A1F7, $A392 | Three attacker image sequences and a six-stage expanding missile use the reference graphics records. |
| $A2B6, $1F20, $A404 | A shot fixes its destination at launch. Both axes use the same flight time and take the division remainder at the start. Moving afterwards can dodge it. |
| $A000, $A03A, $A05C, $A4AE | Laser hits and ship contact award 100 points. Missiles can still hit after the attacker is gone. During death the current flight runs at double first-rank speed and fresh launches wait. |
| $2BB9, $2BD6, $0AE8, $A4DD | The 32 rays in warp_rays.py each toggle a path twice. The second outward pass removes the first. The red pen uses the shared sparkle circuit. |

### Checks and limits

A diagnostic run of the reference program isolated the flight vectors with background drawing bypassed. All 283 distinct positions sampled between snapshots 80 and 400 on mirrored profile 5 occur on the Python path. For example, depth and side reach $2FB7 and $6419. A shot aimed from there at the stationary base starts at $2FB4 and $6404, advances by −157 and −49 and arrives after 68 steps. tests/test_warp.py checks these values, later path samples, escape, scoring, ray erasure, launch counts and the transition through deaths into Flag Ship.

The supplied recording shows the ring around frame 7351, short rays around 7392 and the first attacker around 7421. The Python version starts the rays after 40 updates and uses the 64-tick launch timer. It services half the ray table per frame and allows long rays from tick 160. These are approximations of foreground work. The 60 Hz update does not reproduce every interrupt, draw delay or random choice. Sprite masks approximate hardware intercepts. Exact fades, late-rank difficulty and respawn timing still need comparison.

## Stage 05A • Flag Ship

The game keeps the picture and the hit map together. The original program copies 386 bytes from $A6BF to $DDB0. Two bytes describe the picture, leaving 64 upright columns of six bytes each. Each byte contains four pixels. The Python build stores a fresh copy of those 384 bytes per player in Hull.data.

| Program | What to follow in Python |
|---|---|
| $AC0D, $1DAC | Hull.step adds acceleration before velocity. The ship moves from side $1000 to $8800 in 192 ticks and returns in another 192. After six round trips, its depth velocity reverses. |
| $37B5, $3806, $B181 | Barrier uses the opposite curvature to Astro Battles. A shot checks three columns and clears five. Existing gaps survive a lost base. |
| $AC8D, $ADF8, $AEF8 | Hull.strike scans from below. The first occupied byte must lie in columns 28–41 and rows 2–3 and contain pen 3 to trigger the reactor. Mirroring changes the column lookup. |
| $AE17, $1CB5 | Hull.detach transfers three neighbouring bytes to a falling fragment. Its sideways speed includes both the ship velocity and the impact offset. |
| $AD04, $A8C0, $A915 | Fireballs start narrow, grow and flip. The initial direction mixes random and player-relative aim. The depth acceleration changes after the first 29 ticks. |
| $B116, $AFD6, $2D93 | A hull hit earns 20. The reactor adds 1,000. The finale scatters strips of the picture, cycles the background and sends rays out from the ship. After the fade, the first promotion gives surviving players an extra base under the current switch setting. |

### What was checked

In frame 9840 of the reference recording all 587 occupied hull positions from the opening pose and all 768 barrier positions coincide with coloured pixels. This tests the picture placement only. The shield starts at y=131 on the left and y=168 near the middle. A diagnostic execution of the parent program reached side $8800 at depth $3E80 and returned to $1000 at depth $3D00. The Python movement tests exercise both turns.

The integration test enters from Space Warp, plays through a death using movement and fire, destroys the reactor and reaches Astro Battles at the next rank. Separate tests cover mirrored damage, the shield, falling fragments, fireball growth and the two higher-rank escort positions.

The breakup order, ray spacing and palette timing are approximations. The first-rank recording informed the 820-tick ending and the death pause. Higher-rank escort dives and release timing, simultaneous collisions, hardware randomness and two-player timing still need independent verification.

## Stage 07A • Cabinet

### When does a turn end?

Follow the ordinary loss path through $3405 and the restart at $3346. The current mission still owns the screen. The outer loop at $B9B3 switches PLAYERUP after the mission returns. When control wraps to Player 1 the cabinet calls $B561 to advance the round. RIP allows the survivor to continue alone.

For a controlled MAME check, two coins and Start 2 gave three ships apiece. Forcing the remaining enemy count at $D94B to zero produced the sequence P1 Astro, P2 Astro, P1 Laser, P2 Laser, P1 Galaxians, P2 Galaxians. In a separate run the loss flag at $D94D reduced P1 from three ships to zero before PLAYERUP switched. Four coins and Start 2 gave six each. These were injected state changes to exercise the branch decisions.

In Python each player remembers the next mission due. The first promotion adds a ship to each surviving player once when the shared round ends. One-player starts go straight to the formation. Two-player starts identify the player before play. The F6 shortcut follows the same round logic.

### What is saved?

$B64C spends one or two credits. $B66A spends two or four. GETHSARRAY uses the starting purchase to select one of two tables at $D010 and $D023. Each entry holds three packed decimal bytes. SCANHST walks five positions and shifts lower entries down. An equal score can follow an existing tie if space remains. $B952 processes P1 first and then P2. The player markers are row pointers at $D00F and $D022. $B8BB waits $01C2 ticks for the result display when a score qualifies.

The Python tables use integers and in-memory storage with the default three and six ship settings. No initials, disk save or alternate two/four ship DIP setting is implemented.

### Attract loop

Follow GOS at $BF2D into GOSHOW, the enlarged character routine at $BA45, the logo at $BB7E and the briefing at $BC68. $BF74 dispatches the demonstrations through $B365. In game/cabinet.py each demo owns a separate mission instance. The normal score and ship counters never receive demo events. HALFVOLS shifts each sound volume nibble twice. The mixer approximates this with quarter gain on the effect channels during demos.

The supplied attract AVI sets the first-loop timing targets. The 2,844-tick reel, bounce paths, letter launches, credit illustration, fades and turn pauses are approximations. Real collisions and random dives can change the demo deaths. A second loop can differ from the recording. No AVI or emulator is loaded at runtime.
