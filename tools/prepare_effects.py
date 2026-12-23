"""Turn the supplied 0.5.5 Gorf Sound Browser into the batch capture script."""

from pathlib import Path
import sys


def prepare(source, output):
    script = Path(source).read_text(encoding="utf-8")
    edits = [
        ("BATCH_MIN_AUDITION_SEC = 2.0", "BATCH_MIN_AUDITION_SEC = 5.0"),
        (
            "(busaround)\n  0xC3, 0x01, 0xD4",
            "(busaround)\n  0xDB, 0x10,\n  0xC3, 0x01, 0xD4",
        ),
        ('if takeover("auto") then render_ui_native() end', 'takeover("auto")'),
        (
            "\n  process_inputs()\n",
            """
  io_space:read_u8(0x10)
  if not S.sent and machine_seconds()>12.5 then S.wav_enabled=true; S.sent=start_play_all() end
  if S.sent and not S.batch then machine:exit() end
""",
        ),
        ("  service_batch()\n  render_ui_native()", "  service_batch()\n  -- no UI"),
    ]
    for old, new in edits:
        if script.count(old) != 1:
            raise ValueError(
                "Expected the supplied gorf_sound_browser.lua version 0.5.5"
            )
        script = script.replace(old, new)
    with Path(output).open("x", encoding="utf-8", newline="\n") as f:
        f.write(script)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(
            "Usage: python prepare_effects.py gorf_sound_browser.lua capture_effects.lua"
        )
    prepare(*sys.argv[1:])
