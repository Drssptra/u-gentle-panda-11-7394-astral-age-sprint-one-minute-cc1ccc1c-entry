"""Astral Age Sprint entry point.

The video itself (video.mp4, 48 seconds, vertical) is generated end to
end by make_video.py in this repository: original hooded Star Pilgrim,
nebula skies, chrome geometry, glowing sigils and an original synth
score, with no borrowed clips, art, music or characters.

make.fun's sandbox has no video tools, so the judged artifact is the
sheet of 8 stills (keyframes.jpg, 1004x886) sampled from video.mp4 at
equal spacing with the exact ffmpeg commands in the competition
brief. This program hands that sheet in: it copies keyframes.jpg to
entry.png in the output directory and prints the resulting path.
"""

import os
import shutil
import sys

# The sheet lives beside this file in the repository root.
REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
SHEET_PATH = os.path.join(REPO_ROOT, "keyframes.jpg")

# Gate caps from the brief: at most 1024x1024 pixels and 1 MiB.
MAX_SHEET_BYTES = 1_048_576


def main() -> int:
    if not os.path.isfile(SHEET_PATH):
        print(f"missing keyframe sheet: {SHEET_PATH}", file=sys.stderr)
        return 1

    sheet_bytes = os.path.getsize(SHEET_PATH)
    if sheet_bytes > MAX_SHEET_BYTES:
        print(
            f"keyframe sheet is {sheet_bytes} bytes, over the 1 MiB gate cap",
            file=sys.stderr,
        )
        return 1

    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(output_dir, exist_ok=True)
    entry_path = os.path.join(output_dir, "entry.png")

    # Copy (never move) so the repository sheet stays in place for
    # the second grading run and for make.fun's own re-check.
    shutil.copyfile(SHEET_PATH, entry_path)

    print(entry_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
