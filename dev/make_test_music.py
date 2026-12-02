#!/usr/bin/env python3
"""Generate a small fake music library (sine tones + cover art) for local LMS testing.

Usage (runs inside a throwaway container, no local ffmpeg needed):
    docker run --rm -v "$PWD/dev:/work" -w /work python:3.12-slim sh -c \
      "apt-get update -qq && apt-get install -y -qq ffmpeg >/dev/null && pip install -q pillow && python make_test_music.py"
Output: dev/data/music/<Artist>/<Album>/NN - Title.mp3 + cover.jpg
"""
import pathlib
import subprocess

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).parent / "data" / "music"

ALBUMS = [
    ("Pink Floyd", "Wish You Were Here", (40, 90, 140), [
        "Shine On You Crazy Diamond", "Welcome to the Machine", "Have a Cigar", "Wish You Were Here"]),
    ("Elán", "Hodina slovenčiny", (170, 60, 40), [
        "Kaskadér", "Zaľúbil sa chlapec", "Hodina slovenčiny"]),
    ("Miles Davis", "Kind of Blue", (20, 50, 90), [
        "So What", "Freddie Freeloader", "Blue in Green", "All Blues", "Flamenco Sketches"]),
]


def cover(path: pathlib.Path, artist: str, album: str, rgb: tuple[int, int, int]) -> None:
    size = 600
    img = Image.new("RGB", (size, size), rgb)
    d = ImageDraw.Draw(img)
    # simple diagonal gradient stripes so artwork scaling is visible
    for i in range(0, size * 2, 40):
        shade = tuple(min(255, c + 25) for c in rgb)
        d.line([(i, 0), (0, i)], fill=shade, width=14)
    try:
        font_big = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 56)
        font_small = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 36)
    except OSError:
        font_big = ImageFont.load_default(size=56)
        font_small = ImageFont.load_default(size=36)
    d.text((40, size - 170), album, font=font_big, fill="white")
    d.text((40, size - 90), artist, font=font_small, fill=(230, 230, 230))
    img.save(path, quality=90)


def main() -> None:
    for artist, album, rgb, tracks in ALBUMS:
        folder = ROOT / artist / album
        folder.mkdir(parents=True, exist_ok=True)
        art = folder / "cover.jpg"
        cover(art, artist, album, rgb)
        for n, title in enumerate(tracks, start=1):
            out = folder / f"{n:02d} - {title}.mp3"
            if out.exists():
                continue
            freq = 220 + n * 55
            subprocess.run([
                "ffmpeg", "-loglevel", "error", "-y",
                "-f", "lavfi", "-i", f"sine=frequency={freq}:duration={150 + n * 20}",
                "-i", str(art),
                "-map", "0:a", "-map", "1:v",
                "-c:a", "libmp3lame", "-b:a", "64k", "-c:v", "mjpeg", "-disposition:v", "attached_pic",
                "-metadata", f"title={title}", "-metadata", f"artist={artist}",
                "-metadata", f"album={album}", "-metadata", f"track={n}",
                "-id3v2_version", "3",
                str(out),
            ], check=True)
    print(f"Hotovo: {ROOT}")


if __name__ == "__main__":
    main()
