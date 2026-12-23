"""Optional conversion of MAME captures to game audio. Requires FFmpeg."""

from pathlib import Path
import sys, subprocess, wave
from array import array

TARGET = Path(__file__).resolve().parents[1] / "assets" / "audio"


def convert(path):
    speech = path.stem.startswith("voice_")
    name = path.stem.removeprefix("gorf_sound_")
    dest = TARGET / ("speech" if speech else "effects") / (name + ".ogg")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path)) as src:
        assert src.getsampwidth() == 2, "Use 16-bit PCM WAV"
        rate = src.getframerate()
        samples = array("h", src.readframes(src.getnframes()))
        if sys.byteorder != "little":
            samples.byteswap()
        samples = samples[:: src.getnchannels()]
    # Only remove the outer recording pads. Keep pauses between words.
    first = next((i for i, x in enumerate(samples) if abs(x) > 35), None)
    if first is None:
        raise ValueError(f"Empty recording {path}")
    end = len(samples) - next(i for i, x in enumerate(reversed(samples)) if abs(x) > 35)
    start = max(0, first - int(0.012 * rate))
    duration = (min(len(samples), end + int(0.045 * rate)) - start) / rate
    # Astrocade output is unipolar. Remove DC before applying monitor gain.
    gain = 1.05 if speech else (11 if name in ("player_shot", "zpip", "dive") else 6)
    filters = f"highpass=f=32,volume={gain},afade=t=in:d=0.002,afade=t=out:st={duration-.014}:d=0.014"
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-loglevel",
            "error",
            "-y",
            "-ss",
            str(start / rate),
            "-t",
            str(duration),
            "-i",
            str(path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "48000",
            "-af",
            filters,
            "-c:a",
            "libvorbis",
            "-q:a",
            "6",
            str(dest),
        ],
        check=True,
    )
    print(dest.name, round(duration, 3))


if __name__ == "__main__":
    files = [
        p
        for arg in sys.argv[1:]
        for p in Path(arg).glob("*.wav")
        if p.name.startswith(("voice_", "gorf_sound_"))
    ]
    if not files:
        raise SystemExit(
            "Supply directories containing voice_*.wav or gorf_sound_*.wav"
        )
    for path in sorted(files):
        convert(path)
