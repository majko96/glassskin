# GlassSkin for Jivelite

A modern, Apple Music–inspired touch skin for [Jivelite](https://github.com/ralph-irving/jivelite),
designed for 800×480 displays such as the official Raspberry Pi 7" touchscreen on
[piCorePlayer](https://www.picoreplayer.org/).

- blurred album cover as the background of *Now Playing* **and** of all menus / lists
- rounded artwork everywhere (Now Playing cover, list thumbnails, radio station logos)
- glass buttons and icon tiles, white accent, Roboto typography, Material Symbols icons
- *Now Playing* with large cover, transport controls and a volume slider on screen
- works with stock Jivelite – no C changes, no rebuild

> Status: **beta**. Tested in the Docker environment below; testing on real Raspberry Pi
> hardware is in progress.

## Install

### Applet Installer (recommended)

Requirements: Jivelite connected to a Lyrion Music Server (LMS); the player needs internet access.

**1. Add the repository to LMS** (once)

Open the LMS web UI in a browser (`http://<lms-ip>:9000`), go to *Settings → Plugins*, paste this
URL into **Additional Repositories** at the bottom of the page and click *Apply*:

```
https://github.com/majko96/glassskin/releases/latest/download/repo.xml
```

**2. Install the skin** (on the Jivelite touchscreen)

*Settings → Advanced → Applet Installer → Glass Skin (800x480) → Install*

**3. Restart Jivelite**

*Home → Quit*. Jivelite starts again (on piCorePlayer automatically); the first start unpacks the
graphics, so it may take a few seconds longer.

**4. Select the skin**

*Settings → Screen → Select Skin → Glass Grid (800x480)*, then tap **Keep this skin** immediately –
the confirmation reverts to the previous skin after a few seconds.

Two variants, same look: **Glass Grid** shows the home screen as large app tiles (4 × 2),
**Glass List** as a list. Switch any time in *Select Skin*.

**5. Time format (optional)**

The clock screensaver and the alarm time picker follow Jivelite's own setting, which defaults to
12 hours: *Settings → Screen → Date & Time → Time Format → 24 hours*.

**6. Save (piCorePlayer only – important)**

piCorePlayer runs from RAM: without a backup the skin and the skin choice are lost on the next
reboot. On the touchscreen:

*Settings → piCorePlayer → Save Settings to SD Card*

(alternatively *Backup* in the piCorePlayer web UI, or `pcp bu` over SSH). Reboot once to check
that the skin is still selected.

**Updating:** *Settings → Advanced → Applet Installer* shows new versions; install, *Quit*, and on
piCorePlayer save to SD card again.

**Uninstall:** select another skin, then remove the applet in the Applet Installer (or delete
`~/.jivelite/userpath/applets/GlassSkin`), and on piCorePlayer save to SD card.

### piCorePlayer (manual, via SSH)

```bash
scripts/deploy.sh <pcp-ip-address>
```

Copies the applet to `/home/tc/.jivelite/userpath/applets/GlassSkin`, makes it persistent
(`filetool.sh -b`) and restarts Jivelite. Then on the touchscreen:
*Settings → Screen → Select Skin → Glass Grid (800x480)*.

### Any Jivelite

Copy the `GlassSkin/` folder to `~/.jivelite/userpath/applets/` and restart Jivelite.

## How it works

Jivelite (SDL 1.2) has no blur, no image masks and no API to read pixels. GlassSkin works
around that in Lua only:

| Effect | Technique | Code |
|---|---|---|
| blurred background | `Surface:shrink()` (box average) + smooth `zoom()`, a few passes | `Artwork.lua` `_blur` |
| rounded artwork | background pixels under the corners read via `saveBMP` + a small BMP parser, corners repainted anti-aliased | `Artwork.lua` `_drawRoundedArtwork` |
| rounded thumbnails | thumbnail rebuilt pixel by pixel into an RGBA surface (cached) | `Artwork.lua` `_roundThumb` |
| radio logos | fitted onto an opaque square tile before rounding / blurring | `Artwork.lua` `_normalizeArtwork` |
| clock screensaver | `ClockApplet._openScreensaver` redirected to an own window (the stock clock has no styles for unknown skins) | `GlassClock.lua` |
| frosted context menus | the screen snapshot Jivelite takes as the menu backdrop is shrunk and zoomed back (blur) | `Artwork.lua` `_frostedCapture` |
| alarm time picker | fade overlay above the wheels; tapping a value moves it into the selection band | `Artwork.lua` `_enhanceTimeinput` |
| full-height keyboard | key rows stretched to the bottom of the screen after Jivelite's own layout | `KeyboardLayout.lua` |
| grid home | second skin entry (`skinGrid`) styles only the root home window as `home_grid` | `GlassSkinApplet.lua` `_gridHome` |
| volume row on Now Playing | second row inside the single `npcontrols` group via borders and 16-bit wrap-around in `jive_group.c` | `GlassSkinApplet.lua` `_row2Border` |

To get there, a few Jivelite functions are wrapped: `Icon.setValue`, `SlimServer.fetchArtwork`,
`Window.show`, `ContextMenuWindow._capture`, `Keyboard._layout`, `Timeinput.addTimeInputWidgets` and `appletManager:loadApplet`
(to patch the Clock applet). Every wrapper checks that GlassSkin is the active skin and falls back to the
original behaviour on any error.

## Project layout

| Path | Contents |
|---|---|
| `GlassSkin/` | the applet (this is what gets installed) |
| `GlassSkin/GlassSkinApplet.lua` | styles / layout (structure derived from JogglerSkin) |
| `GlassSkin/Artwork.lua` | runtime effects (blur, rounding, icon replacement) |
| `GlassSkin/GlassClock.lua` | clock screensaver |
| `GlassSkin/KeyboardLayout.lua` | full-height on-screen keyboard |
| `GlassSkin/Tokens.lua` | design tokens – **generated** |
| `GlassSkin/images/` | graphics – **generated** (except `Clocks/`, stock clock fallback) |
| `tools/generate_assets.py` | renders all graphics and `Tokens.lua` from the design tokens |
| `tools/check_assets.py` | verifies every referenced image exists (`--prune` removes unused ones) |
| `tools/fetch_fonts.sh` | downloads source fonts (Roboto, Material Symbols) |
| `dev/` | local test environment (Docker) |
| `scripts/deploy.sh` | install to a piCorePlayer over SSH |
| `scripts/package.py` | builds the Applet Installer package + `repo.xml` into `dist/` |

## Development

```bash
python3 -m venv .venv && .venv/bin/pip install pillow fonttools
tools/fetch_fonts.sh
.venv/bin/python tools/generate_assets.py
.venv/bin/python tools/check_assets.py
```

Design changes (colours, sizes) go into the token section at the top of
`tools/generate_assets.py`; never edit the PNGs or `Tokens.lua` by hand.

### Local test environment

Runs Jivelite (built from source) on a virtual 800×480 display, a Lyrion Music Server with a
generated test library and a headless squeezelite player:

```bash
cd dev
docker compose up -d --build
open "http://localhost:6080/vnc.html?autoconnect=1&resize=off"   # the "touchscreen"
open http://localhost:9000                                         # LMS web UI
```

- test music: see the header of `dev/make_test_music.py`
- reload after changes: `dev/restart.sh`
- screenshot / click: `dev/shot.sh <name>`, `dev/click.sh <x> <y>`

## Known limitations

- 800×480 only.
- The visualizer and "text only" Now Playing views are not offered.
- After Jivelite starts, the background is neutral until the first cover has been processed.

## License

BSD (see `LICENSE`), derived from JogglerSkin / Jivelite. Roboto: SIL OFL 1.1.
Icons rendered from Material Symbols: Apache 2.0.
