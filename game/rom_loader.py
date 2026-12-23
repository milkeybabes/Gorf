"""Sparse graphics records only. Addresses are keys for the supplied decoder."""

import json
from pathlib import Path


class GorfROM:
    def __init__(self):
        records = json.loads(
            (
                Path(__file__).resolve().parents[1] / "assets" / "graphics.json"
            ).read_text()
        )
        self.data = {}
        for addr, payload in records.items():
            for i, b in enumerate(bytes.fromhex(payload)):
                self.data[int(addr, 16) + i] = b
        self.loaded = True

    def read_byte(self, addr):
        return self.data[addr]

    def read_bytes(self, addr, length):
        return bytes(self.data[i] for i in range(addr, addr + length))
