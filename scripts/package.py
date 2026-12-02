#!/usr/bin/env python3
"""Build the GlassSkin applet package + repository XML for Jivelite's Applet Installer.

    python3 scripts/package.py --version 0.1.0 --base-url https://github.com/<owner>/<repo>/releases/download/v0.1.0

Output in dist/:
    GlassSkin-<version>.zip   the applet package (flat, see below)
    repo.xml                  LMS repository file ("Additional Repositories" in LMS settings)

Facts this relies on (jivelite SetupAppletInstallerApplet.lua):
  * the installer asks LMS for 'jiveapplets' with target = System:getMachine() = "jivelite"
  * the zip is extracted into <userpath>/applets/<name>/, so no top-level folder in the zip
  * its zip sink breaks on directory entries (calls :close() on the string 'DIR'), so the
    package must be FLAT: Lua files at the root + assets.zip with fonts/ and images/, which
    GlassSkinMeta.lua extracts on the next start (the installer restarts Jivelite itself)
  * the zip's SHA-1 from repo.xml is verified before extraction
"""
from __future__ import annotations

import argparse
import hashlib
import pathlib
import sys
import zipfile
from xml.sax.saxutils import escape

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKIN = ROOT / "GlassSkin"
DIST = ROOT / "dist"
NAME = "GlassSkin"

SKIP = {".DS_Store"}


def _assets_zip() -> bytes:
    """fonts/ + images/ (with directory entries, parents first) as an in-memory zip."""
    import io
    files = sorted(p for d in ("fonts", "images") for p in (SKIN / d).rglob("*")
                   if p.is_file() and p.name not in SKIP)
    dirs = sorted({d for p in files for d in p.relative_to(SKIN).parents if str(d) != "."},
                  key=lambda d: (len(d.parts), str(d)))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for d in dirs:
            info = zipfile.ZipInfo(d.as_posix() + "/")
            info.external_attr = 0o40755 << 16
            z.writestr(info, "")
        for f in files:
            z.write(f, f.relative_to(SKIN).as_posix())
    return buf.getvalue()


def build_zip(version: str) -> pathlib.Path:
    DIST.mkdir(exist_ok=True)
    out = DIST / f"{NAME}-{version}.zip"
    top = sorted(p for p in SKIN.iterdir() if p.is_file() and p.name not in SKIP)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in top:
            z.write(f, f.name)
        # already compressed content: store, the outer deflate would gain nothing
        z.writestr(zipfile.ZipInfo("assets.zip"), _assets_zip(), compress_type=zipfile.ZIP_STORED)
    return out


def repo_xml(version: str, url: str, sha: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<extensions>
  <details>
    <title lang="EN">GlassSkin</title>
  </details>
  <applets>
    <applet name="{NAME}" version="{escape(version)}" target="jivelite" maxTarget="*">
      <title lang="EN">Glass Skin (800x480)</title>
      <desc lang="EN">Modern glass skin for 800x480 touch screens: blurred cover backgrounds, rounded artwork, on-screen volume.</desc>
      <creator>GlassSkin authors</creator>
      <url>{escape(url)}</url>
      <sha>{sha}</sha>
    </applet>
  </applets>
</extensions>
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True)
    ap.add_argument("--base-url", required=True, help="public URL of the folder that will host the zip")
    args = ap.parse_args()

    if not (SKIN / f"{NAME}Applet.lua").exists():
        print(f"{SKIN} does not look like the applet folder", file=sys.stderr)
        return 1

    z = build_zip(args.version)
    sha = hashlib.sha1(z.read_bytes()).hexdigest()
    url = f"{args.base_url.rstrip('/')}/{z.name}"
    (DIST / "repo.xml").write_text(repo_xml(args.version, url, sha))
    print(f"{z}  ({z.stat().st_size // 1024} kB)  sha1={sha}")
    print(f"{DIST / 'repo.xml'}  -> zip url {url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
