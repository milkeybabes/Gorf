"""Audition a single recording, a group or the entire catalogue."""

from pathlib import Path
import sys
import csv
import pygame

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game"))
from cabinet_audio import BANK, CabinetAudio


def main():
    with (BANK / "index.csv").open(encoding="utf-8", newline="") as f:
        items = list(csv.reader(f))
    query = " ".join(sys.argv[1:]).lower()
    if not query or query == "--list":
        print(
            "Use python tools/listen.py followed by speech, effects, all, or a search such as captain."
        )
        for group, name, label in items:
            print(f"{name:22} {label}")
        return
    audio = CabinetAudio()
    if not audio.channels:
        raise SystemExit("Cannot open the sound device")
    try:
        for group, name, label in items:
            if query == "all" or query in " ".join((group, name, label)).lower():
                print(name, label, flush=True)
                ch = audio.channels[3]
                ch.play(audio.clips[name])
                while ch.get_busy():
                    pygame.time.wait(25)
                pygame.time.wait(200)
    except KeyboardInterrupt:
        pass
    finally:
        pygame.mixer.quit()


if __name__ == "__main__":
    main()
