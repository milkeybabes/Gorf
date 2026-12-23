"""Upright Astrocade raster. Brightness is generated after collision detection."""

from functools import lru_cache
import math
import struct

PERIOD = (1 << 17) - 1
CLOCKS = 455
FRAME = 262 * CLOCKS
# $8771 and port 09 = $0D, with the monitor rotated.
SKY = (0xDB, 0x65, 0xA4, 0x4A)
GROUND = (0xDB, 0x65, 0x53, 0x07)
SPLIT = 320 - 8 * 13


def single(value):
    return struct.unpack("f", struct.pack("f", value))[0]


@lru_cache(None)
def rgb(register, brightness=None):
    """Five hue bits. The sparkle circuit supplies one more brightness bit."""
    hue = register >> 3
    angle = math.tau * hue / 32
    light = single((2 * (register & 7) if brightness is None else brightness) / 15)
    red = single(light + single(0.75 * math.sin(angle))) if hue else light
    blue = single(light + single(1.15 * math.cos(angle))) if hue else light
    green = single(
        single(
            single(light - single(single(0.299) * red)) - single(single(0.114) * blue)
        )
        / single(0.587)
    )
    return tuple(max(0, min(255, int(single(c * 255)))) for c in (red, green, blue))


def sparkle_table():
    # 17-stage feedback register. Low byte FE gates the stationary star mask.
    state = 0
    levels = bytearray()
    for _ in range(PERIOD):
        feedback = 1 ^ (state & 1) ^ ((state >> 12) & 1)
        state = (state >> 1) | (feedback << 16)
        level = sum(
            ((state >> tap) & 1) << bit for bit, tap in enumerate((8, 16, 12, 4))
        )
        levels.append(level | (16 if state & 255 == 254 else 0))
    return bytes(levels)


NOISE = sparkle_table()
STARS = [
    (x, y) for x in range(204) for y in range(320) if NOISE[x * CLOCKS + 335 - y] & 16
]
GREY = tuple(rgb(7, n) for n in range(16))
RED = tuple(rgb(0x4A, n) for n in range(16))


def phase(frame):
    return (frame * FRAME + 22 * CLOCKS + 335) % PERIOD


def intensity(base, x, y):
    return NOISE[(base + x * CLOCKS - y) % PERIOD] & 15


def ink(base, x, y, index):
    # $369C latch pattern 0A,09,07,05 selects only pen 3 for Astro.
    if index == 3:
        return (RED if y < SPLIT else GREY)[intensity(base, x, y)]
    return rgb((SKY if y < SPLIT else GROUND)[index])


def terrain(bits):
    """$8354 reads the low bit of a program byte every four upright columns."""
    pattern = 128
    for x in range(192):
        if x % 4 == 0:
            pattern = (
                (pattern << 1 if bits >> (x // 4) & 1 else pattern >> 1) | 128
            ) & 255
        for y in range(8 if 192 - x < 136 else 4):
            if pattern & (128 >> y):
                yield x, 319 - y


# 48 sampled bits from $0000 + 320*n. $8354 expands them into a skyline.
LAND = tuple(terrain(0xE89C1AB36EDE))
SPACE = ((0, 0, 0), rgb(0x75), rgb(0xFC), rgb(0x4A))
