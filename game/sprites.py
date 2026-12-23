"""
sprites.py - Educational Astrocade 2bpp Sprite & 1bpp Font Decoder
==================================================================
Decodes Gorf's authentic sprite patterns and character font directly
from extracted graphics records. No CPU emulation is used.

How Gorf's Graphics Hardware Works:
1. 2bpp Packed Sprites (`writep` format):
   - Byte 0: `width_bytes`  (each byte holds 4 pixels -> pixel width = width_bytes * 4)
   - Byte 1: `height_rows`  (number of horizontal scanlines in raw ROM orientation)
   - Following `width_bytes * height_rows` bytes:
     Each byte stores 4 pixels, MSB first:
       bits 7..6 -> pixel 0 (color index 0..3)
       bits 5..4 -> pixel 1 (color index 0..3)
       bits 3..2 -> pixel 2 (color index 0..3)
       bits 1..0 -> pixel 3 (color index 0..3)

2. Vertical Cabinet Rotation (90 degrees CCW):
   - Bally's Astrocade hardware scans horizontally (320x204).
   - Midway mounted the CRT monitor rotated 90 degrees counter-clockwise
     in the Gorf arcade cabinet (204x320 vertical display).
   - Therefore, raw ROM sprites (like `GORF_SHIP`) point to the RIGHT in ROM,
     and rotating them 90 degrees CCW turns them upright (pointing UP).

3. 1bpp Character Font (`CHRTBL` at $076A):
   - 39 glyphs: Space, 0-9, A-Z, ':', and Copyright symbol.
   - Each glyph is 12 bytes = 6 consecutive columns x 2 bytes (16 bits) per column,
     stored lying on its side for the vertical monitor.
   - The Astrocade Pattern Board's "Magic Expand" (`XPAND` port $19) expands
     every 1-bit pixel into a 2-bit color index (0 for background, fg_index for set bits).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from rom_loader import GorfROM


@dataclass(frozen=True)
class SpriteDef:
    name: str
    addr: int
    width_bytes: int
    height_rows: int
    category: str

    @property
    def raw_pixel_width(self) -> int:
        return self.width_bytes * 4

    @property
    def raw_pixel_height(self) -> int:
        return self.height_rows


@dataclass
class SpriteBitmap:
    """Decoded 2-bit-per-pixel image (values 0..3)."""

    name: str
    addr: int
    pixels: list[list[int]]  # pixels[y][x] in 0..3
    raw_width: int
    raw_height: int
    rotated_ccw: bool

    @property
    def width(self) -> int:
        return len(self.pixels[0]) if self.pixels else 0

    @property
    def height(self) -> int:
        return len(self.pixels)

    def to_ascii(self, chars: str = ".123") -> str:
        """Render the decoded bitmap as readable ASCII art for educational inspection."""
        return "\n".join("".join(chars[px] for px in row) for row in self.pixels)

    def to_surface(
        self,
        palette_rgb: Sequence[tuple[int, int, int]],
        scale: int = 1,
        transparent_zero: bool = True,
    ):
        """Convert this 2bpp bitmap into a pygame.Surface."""
        import pygame

        surf = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        surf.fill((0, 0, 0, 0))
        for y, row in enumerate(self.pixels):
            for x, color_idx in enumerate(row):
                if color_idx == 0 and transparent_zero:
                    continue
                r, g, b = palette_rgb[color_idx & 0x03]
                surf.set_at((x, y), (r, g, b, 255))
        if scale > 1:
            surf = pygame.transform.scale(
                surf, (self.width * scale, self.height * scale)
            )
        return surf


def rotate_grid_ccw_90(grid: list[list[int]]) -> list[list[int]]:
    """Rotate a 2D pixel grid 90 degrees counter-clockwise (horizontal -> vertical cabinet)."""
    if not grid or not grid[0]:
        return []
    src_h = len(grid)
    src_w = len(grid[0])
    # New pixel at (new_y, new_x) comes from (src_y = new_x, src_x = src_w - 1 - new_y)
    return [
        [grid[new_x][src_w - 1 - new_y] for new_x in range(src_h)]
        for new_y in range(src_w)
    ]


def decode_2bpp_sprite(
    rom: GorfROM,
    addr: int,
    name: str = "",
    rotate_ccw: bool = True,
) -> SpriteBitmap:
    """
    Decode a Gorf `writep` sprite starting at `addr` in ROM.
    Reads the 2-byte header (width_bytes, height_rows) directly from ROM.
    """
    width_bytes = rom.read_byte(addr)
    height_rows = rom.read_byte(addr + 1)
    payload = rom.read_bytes(addr + 2, width_bytes * height_rows)

    raw_grid: list[list[int]] = []
    idx = 0
    for _row in range(height_rows):
        row_pixels: list[int] = []
        for _col_byte in range(width_bytes):
            b = payload[idx]
            idx += 1
            # Unpack 4 pixels per byte, MSB first
            row_pixels.append((b >> 6) & 0x03)
            row_pixels.append((b >> 4) & 0x03)
            row_pixels.append((b >> 2) & 0x03)
            row_pixels.append(b & 0x03)
        raw_grid.append(row_pixels)

    pixels = rotate_grid_ccw_90(raw_grid) if rotate_ccw else raw_grid
    return SpriteBitmap(
        name=name or f"SPRITE_${addr:04X}",
        addr=addr,
        pixels=pixels,
        raw_width=width_bytes * 4,
        raw_height=height_rows,
        rotated_ccw=rotate_ccw,
    )


# ---------------------------------------------------------------------------
# Gorf Standard Character Set (CHRTBL at $076A in gorf-a.bin)
# ---------------------------------------------------------------------------
CHRTBL_ADDR = 0x076A
CHRTBL_GLYPH_BYTES = 12  # 6 rows (columns when rotated) x 2 bytes (16 bits)
CHRTBL_CHARS = " 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ:©"


def decode_font_glyph(
    rom: GorfROM,
    char: str,
    fg_color_index: int = 3,
    rotate_ccw: bool = True,
) -> SpriteBitmap:
    """
    Decode a single 1bpp character from Gorf's `CHRTBL` ($076A) and expand
    it into a 2bpp SpriteBitmap (simulating the Pattern Board's XPAND port $19).

    Each glyph in ROM is 6 rows x 2 bytes (16 bits wide, 6 rows tall in raw ROM).
    Rotating 90 degrees CCW produces an upright 6-wide x 16-tall character glyph
    (active pixels occupy the middle 12 rows).
    """
    ch = char.upper() if len(char) == 1 else " "
    glyph_idx = CHRTBL_CHARS.find(ch)
    if glyph_idx == -1:
        glyph_idx = 0  # Fallback to space

    addr = CHRTBL_ADDR + glyph_idx * CHRTBL_GLYPH_BYTES
    raw = rom.read_bytes(addr, CHRTBL_GLYPH_BYTES)

    # Raw layout: 6 rows of 16 bits (2 bytes per row, MSB first)
    raw_grid: list[list[int]] = []
    for r in range(6):
        hi = raw[r * 2]
        lo = raw[r * 2 + 1]
        word16 = (hi << 8) | lo
        row_pixels = [
            fg_color_index if (word16 & (1 << (15 - bit))) else 0 for bit in range(16)
        ]
        raw_grid.append(row_pixels)

    pixels = rotate_grid_ccw_90(raw_grid) if rotate_ccw else raw_grid
    return SpriteBitmap(
        name=f"CHAR_{ch!r}",
        addr=addr,
        pixels=pixels,
        raw_width=16,
        raw_height=6,
        rotated_ccw=rotate_ccw,
    )


def render_rom_text(
    rom: GorfROM,
    text: str,
    palette_rgb: Sequence[tuple[int, int, int]],
    fg_color_index: int = 3,
    scale: int = 1,
    spacing: int = 1,
):
    """Render a string using Gorf's authentic ROM character font (CHRTBL)."""
    import pygame

    glyphs = [
        decode_font_glyph(rom, ch, fg_color_index=fg_color_index, rotate_ccw=True)
        for ch in text
    ]
    if not glyphs:
        return pygame.Surface((1, 1), pygame.SRCALPHA)

    char_w = glyphs[0].width  # 6 pixels
    char_h = glyphs[0].height  # 16 pixels
    total_w = len(glyphs) * (char_w + spacing) - spacing
    surf = pygame.Surface((max(1, total_w), char_h), pygame.SRCALPHA)
    surf.fill((0, 0, 0, 0))

    x_cursor = 0
    for g in glyphs:
        g_surf = g.to_surface(palette_rgb, scale=1, transparent_zero=True)
        surf.blit(g_surf, (x_cursor, 0))
        x_cursor += char_w + spacing

    if scale > 1:
        surf = pygame.transform.scale(
            surf, (surf.get_width() * scale, surf.get_height() * scale)
        )
    return surf


# ---------------------------------------------------------------------------
# Sprites from Gorf_Disassembly.asm & gorf.zip
# ---------------------------------------------------------------------------
SPRITE_CATALOG: tuple[SpriteDef, ...] = (
    SpriteDef("GORF_PLAYER1", 0x2204, 2, 8, "Common / Gorf"),
    SpriteDef("GORF_PLAYER2", 0x2216, 2, 8, "Common / Gorf"),
    SpriteDef("GORF_SHIP", 0x2228, 4, 13, "Common / Gorf"),
    SpriteDef("GORF_SHIP_SMALL", 0x225E, 3, 11, "Common / Gorf"),
    SpriteDef("GORF_BOUNCE_DOWN", 0x2281, 5, 15, "Common / Gorf"),
    SpriteDef("GORF_BOUNCE_UP", 0x22CE, 5, 15, "Common / Gorf"),
    SpriteDef("GORF_EXTREME_SMALL", 0x231B, 2, 5, "Common / Gorf"),
    SpriteDef("GORF_VERY_VERY_SMALL", 0x2327, 3, 7, "Common / Gorf"),
    SpriteDef("GORF_MINI", 0x233E, 2, 3, "Common / Gorf"),
    SpriteDef("GORF_VERY_SMALL", 0x2346, 3, 9, "Common / Gorf"),
    SpriteDef("GORF_SMALL", 0x2363, 4, 12, "Common / Gorf"),
    SpriteDef("GORF_EXPLODE_SMALL", 0x2395, 3, 12, "Common / Gorf"),
    SpriteDef("GORF_UNK", 0x23BB, 4, 17, "Common / Gorf"),
    SpriteDef("GORF_LINE", 0x2401, 3, 1, "Common / Gorf"),
    SpriteDef("GORF_LINE2", 0x2406, 1, 1, "Common / Gorf"),
    SpriteDef("GORF_EXPLODE", 0x2409, 6, 23, "Common / Gorf"),
    SpriteDef("GORF_EXPLODE2", 0x2495, 5, 22, "Common / Gorf"),
    SpriteDef("GORF_EXPLODE3", 0x2505, 5, 23, "Common / Gorf"),
    SpriteDef("GORF_EXPLODE4", 0x257A, 5, 23, "Common / Gorf"),
    SpriteDef("GORF_UNK2", 0x25EF, 2, 11, "Common / Gorf"),
    SpriteDef("GORF_UNK3", 0x2607, 2, 11, "Common / Gorf"),
    SpriteDef("GORF_UNK4", 0x261F, 2, 12, "Common / Gorf"),
    SpriteDef("GORF_UNK5", 0x2639, 2, 11, "Common / Gorf"),
    SpriteDef("GORF_UNK6", 0x2651, 2, 11, "Common / Gorf"),
    SpriteDef("ASTRO_BATTLES_ALIEN_A_1", 0x8005, 2, 8, "Mission 1: Astro Battles"),
    SpriteDef("ASTRO_BATTLES_ALIEN_A_2", 0x8017, 2, 8, "Mission 1: Astro Battles"),
    SpriteDef("ASTRO_BATTLES_ALIEN_B_1", 0x8029, 2, 11, "Mission 1: Astro Battles"),
    SpriteDef("ASTRO_BATTLES_ALIEN_B_2", 0x8041, 2, 11, "Mission 1: Astro Battles"),
    SpriteDef("ASTRO_BATTLES_ALIEN_C_1", 0x8059, 2, 12, "Mission 1: Astro Battles"),
    SpriteDef("ASTRO_BATTLES_ALIEN_C_2", 0x8073, 2, 12, "Mission 1: Astro Battles"),
    SpriteDef("ASTRO_BATTLES_TALL_CRAFT", 0x808D, 2, 18, "Mission 1: Astro Battles"),
    SpriteDef("ASTRO_BATTLES_COMPACT_CRAFT", 0x80B3, 2, 11, "Mission 1: Astro Battles"),
    SpriteDef("ASTRO_BATTLES_NARROW_BOLT", 0x80CB, 1, 8, "Mission 1: Astro Battles"),
    SpriteDef("ASTRO_BATTLES_PROJECTILE_1", 0x80D5, 2, 3, "Mission 1: Astro Battles"),
    SpriteDef("ASTRO_BATTLES_PROJECTILE_2", 0x80DD, 2, 3, "Mission 1: Astro Battles"),
    SpriteDef(
        "ASTRO_BATTLES_INVADER_BULLET_1", 0x80E5, 2, 3, "Mission 1: Astro Battles"
    ),
    SpriteDef("ASTRO_BATTLES_PROJECTILE_4", 0x80ED, 2, 3, "Mission 1: Astro Battles"),
    SpriteDef("ASTRO_BATTLES_PROJECTILE_5", 0x80F5, 2, 3, "Mission 1: Astro Battles"),
    SpriteDef("ASTRO_BATTLES_PROJECTILE_6", 0x80FD, 2, 3, "Mission 1: Astro Battles"),
    SpriteDef("ASTRO_BATTLES_PROJECTILE_7", 0x8105, 2, 3, "Mission 1: Astro Battles"),
    SpriteDef(
        "ASTRO_BATTLES_INVADER_BULLET_2", 0x810D, 2, 3, "Mission 1: Astro Battles"
    ),
    SpriteDef("LASER_ATTACK_RED_WINGED_BUG", 0x8AD7, 3, 11, "Mission 2: Laser Attack"),
    SpriteDef(
        "LASER_ATTACK_YELLOW_WINGED_BUG_1", 0x8AFA, 2, 11, "Mission 2: Laser Attack"
    ),
    SpriteDef("LASER_ATTACK_BUG_SHIP_2", 0x8B12, 3, 10, "Mission 2: Laser Attack"),
    SpriteDef("LASER_ATTACK_BUG_SHIP_3", 0x8B32, 3, 10, "Mission 2: Laser Attack"),
    SpriteDef("LASER_ATTACK_BUG_SHIP_4", 0x8B52, 3, 10, "Mission 2: Laser Attack"),
    SpriteDef("LASER_ATTACK_BUG_SHIP_COMPACT", 0x8B72, 3, 8, "Mission 2: Laser Attack"),
    SpriteDef("GALAXIANS_FORMATION_ALIEN_A_1", 0x91FF, 2, 11, "Mission 3: Galaxians"),
    SpriteDef("GALAXIANS_FORMATION_ALIEN_A_2", 0x9217, 2, 11, "Mission 3: Galaxians"),
    SpriteDef("GALAXIANS_FORMATION_ALIEN_B_1", 0x922F, 2, 11, "Mission 3: Galaxians"),
    SpriteDef("GALAXIANS_FORMATION_ALIEN_B_2", 0x9247, 2, 11, "Mission 3: Galaxians"),
    SpriteDef("GALAXIANS_FORMATION_ALIEN_C_1", 0x925F, 2, 11, "Mission 3: Galaxians"),
    SpriteDef("GALAXIANS_FORMATION_ALIEN_C_2", 0x9277, 2, 11, "Mission 3: Galaxians"),
    SpriteDef("GALAXIANS_COMMON_SHIP", 0x928F, 3, 11, "Mission 3: Galaxians"),
    SpriteDef("GALAXIANS_WHITE_RED_DIVE_1", 0x92B2, 3, 12, "Mission 3: Galaxians"),
    SpriteDef("GALAXIANS_WHITE_RED_DIVE_2", 0x92D8, 3, 12, "Mission 3: Galaxians"),
    SpriteDef("GALAXIANS_WHITE_RED_DIVE_3", 0x92FE, 3, 11, "Mission 3: Galaxians"),
    SpriteDef("GALAXIANS_WHITE_RED_DIVE_4", 0x9321, 3, 8, "Mission 3: Galaxians"),
    SpriteDef("GALAXIANS_RED_GREEN_DIVE_1", 0x933B, 3, 12, "Mission 3: Galaxians"),
    SpriteDef("GALAXIANS_RED_GREEN_DIVE_2", 0x9361, 3, 12, "Mission 3: Galaxians"),
    SpriteDef("GALAXIANS_RED_GREEN_DIVE_3", 0x9387, 3, 11, "Mission 3: Galaxians"),
    SpriteDef("GALAXIANS_RED_GREEN_DIVE_4", 0x93AA, 3, 8, "Mission 3: Galaxians"),
    SpriteDef("GALAXIANS_WHITE_GREEN_DIVE_1", 0x93C4, 3, 12, "Mission 3: Galaxians"),
    SpriteDef("GALAXIANS_WHITE_GREEN_DIVE_2", 0x93EA, 3, 12, "Mission 3: Galaxians"),
    SpriteDef("GALAXIANS_WHITE_GREEN_DIVE_3", 0x9410, 3, 11, "Mission 3: Galaxians"),
    SpriteDef("GALAXIANS_WHITE_GREEN_DIVE_4", 0x9433, 3, 8, "Mission 3: Galaxians"),
    SpriteDef("GALAXIANS_SHIELD_SHIP_1", 0x944D, 3, 11, "Mission 3: Galaxians"),
    SpriteDef("GALAXIANS_SHIELD_SHIP_2", 0x9470, 3, 11, "Mission 3: Galaxians"),
    SpriteDef("GALAXIANS_SHIELD_SHIP_3", 0x9493, 3, 11, "Mission 3: Galaxians"),
    SpriteDef("GALAXIANS_SHIELD_SHIP_4", 0x94B6, 3, 11, "Mission 3: Galaxians"),
    SpriteDef("SPACE_WARP_OBJECT_A_LARGE", 0x9E38, 3, 11, "Mission 4: Space Warp"),
    SpriteDef("SPACE_WARP_OBJECT_A_MEDIUM", 0x9E5B, 2, 9, "Mission 4: Space Warp"),
    SpriteDef("SPACE_WARP_OBJECT_A_SMALL", 0x9E6F, 2, 7, "Mission 4: Space Warp"),
    SpriteDef("SPACE_WARP_OBJECT_A_TINY", 0x9E7F, 1, 4, "Mission 4: Space Warp"),
    SpriteDef("SPACE_WARP_OBJECT_B_LARGE", 0x9E85, 3, 11, "Mission 4: Space Warp"),
    SpriteDef("SPACE_WARP_OBJECT_B_MEDIUM", 0x9EA8, 3, 9, "Mission 4: Space Warp"),
    SpriteDef("SPACE_WARP_OBJECT_B_TINY", 0x9EC5, 1, 3, "Mission 4: Space Warp"),
    SpriteDef("SPACE_WARP_RED_SPARKLE", 0x9ECA, 2, 7, "Mission 4: Space Warp"),
    SpriteDef("SPACE_WARP_RED_SPARKLE_SMALL", 0x9EDA, 2, 5, "Mission 4: Space Warp"),
    SpriteDef("SPACE_WARP_WHITE_SPARKLE_TINY_1", 0x9EE6, 1, 3, "Mission 4: Space Warp"),
    SpriteDef("SPACE_WARP_WHITE_SPARKLE_TINY_2", 0x9EEB, 1, 4, "Mission 4: Space Warp"),
    SpriteDef("SPACE_WARP_WHITE_OBJECT_SMALL", 0x9EF1, 2, 5, "Mission 4: Space Warp"),
    SpriteDef("SPACE_WARP_WHITE_OBJECT_MEDIUM", 0x9EFD, 2, 6, "Mission 4: Space Warp"),
    SpriteDef("SPACE_WARP_WHITE_OBJECT_LARGE_1", 0x9F0B, 3, 9, "Mission 4: Space Warp"),
    SpriteDef("SPACE_WARP_WHITE_OBJECT_LARGE_2", 0x9F28, 3, 9, "Mission 4: Space Warp"),
    SpriteDef("FLAG_SHIP_HULL", 0xA6BF, 6, 64, "Mission 5: Flag Ship"),
    SpriteDef("FLAG_SHIP_FIREBALL_SEED", 0xA841, 2, 5, "Mission 5: Flag Ship"),
    SpriteDef("FLAG_SHIP_FIREBALL_STREAK", 0xA84D, 3, 3, "Mission 5: Flag Ship"),
    SpriteDef("FLAG_SHIP_FIREBALL_SMALL", 0xA858, 3, 5, "Mission 5: Flag Ship"),
    SpriteDef("FLAG_SHIP_FIREBALL_MEDIUM", 0xA869, 3, 7, "Mission 5: Flag Ship"),
    SpriteDef("FLAG_SHIP_FIREBALL_LARGE", 0xA880, 3, 9, "Mission 5: Flag Ship"),
    SpriteDef("FLAG_SHIP_FIREBALL_FULL", 0xA89D, 3, 11, "Mission 5: Flag Ship"),
)

SPRITE_BY_NAME: dict[str, SpriteDef] = {s.name: s for s in SPRITE_CATALOG}
