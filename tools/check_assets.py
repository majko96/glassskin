#!/usr/bin/env python3
"""Check that every image referenced by the GlassSkin Lua code exists, and optionally remove
images nobody references.

    .venv/bin/python tools/check_assets.py            # report, exit 1 on missing images
    .venv/bin/python tools/check_assets.py --prune    # also delete unreferenced images

Kept even when not referenced literally:
  * Clocks/**          - used by Jivelite's Clock screensaver via applets/<skin>/images/Clocks
  * Modern/**          - generated, file names are composed at runtime
  * IconsResized/*_touch.png, *_grid.png, *_<size>.png
                       - generated, names composed with skinSuffix ("touch") / SERVER_ICON_MAP
"""
from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKIN = ROOT / "GlassSkin"
IMG = SKIN / "images"
KEEP_DIRS = ("Clocks/", "Modern/")
KEEP_RE = re.compile(r"^IconsResized/.+_(touch|grid|\d+)\.png$")


def referenced() -> set[str]:
    refs: set[str] = set()
    for lua in SKIN.glob("*.lua"):
        text = lua.read_text()
        refs.update(re.findall(r'"((?:[A-Za-z0-9_]+/)+[A-Za-z0-9_.\-]+\.png)"', text))
    return refs


def main() -> int:
    refs = referenced()
    existing = {p.relative_to(IMG).as_posix() for p in IMG.rglob("*.png")}

    missing = sorted(r for r in refs if r not in existing)
    unused = sorted(e for e in existing if e not in refs and not e.startswith(KEEP_DIRS) and not KEEP_RE.match(e))

    for m in missing:
        print(f"MISSING  {m}")
    print(f"{len(refs)} referenced, {len(existing)} present, {len(missing)} missing, {len(unused)} unused")

    if "--prune" in sys.argv:
        for u in unused:
            (IMG / u).unlink()
        for d in sorted((p for p in IMG.rglob("*") if p.is_dir()), reverse=True):
            if not any(d.iterdir()):
                d.rmdir()
        print(f"pruned {len(unused)} files")

    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
