"""Astral Age Sprint entry: publish the keyframe still as entry.png."""

import os
import shutil
import sys


def source_image():
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(here, "keyframes.jpg")


def main():
    src = source_image()
    if not os.path.isfile(src):
        print("error: keyframes.jpg not found beside main.py", file=sys.stderr)
        raise SystemExit(1)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    dest = os.path.join(out_dir, "entry.png")
    shutil.copyfile(src, dest)
    print(dest)


if __name__ == "__main__":
    main()
