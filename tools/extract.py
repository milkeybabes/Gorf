"""Optional offline rebuild from the supplied parent set."""

import sys, json, zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "game"))
from sprites import SPRITE_CATALOG, CHRTBL_ADDR, CHRTBL_CHARS


def extract(path):
    with zipfile.ZipFile(path) as z:
        banks = [z.read("gorf-" + c + ".bin") for c in "abcdefgh"]
    assert all(len(b) == 4096 for b in banks)
    data = b"".join(banks[:4]) + bytes(16384) + b"".join(banks[4:])
    assert data[0x8334:0x833C].hex() == "5980598029800580"
    records = {}
    for sprite in SPRITE_CATALOG:
        a = sprite.addr
        records[f"{a:04X}"] = data[a : a + 2 + data[a] * data[a + 1]].hex()
    records[f"{CHRTBL_ADDR:04X}"] = data[
        CHRTBL_ADDR : CHRTBL_ADDR + 12 * len(CHRTBL_CHARS)
    ].hex()
    (root / "assets" / "graphics.json").write_text(json.dumps(records, indent=2))


if __name__ == "__main__":
    extract(sys.argv[1])
