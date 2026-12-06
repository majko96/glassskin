#!/usr/bin/env python3
"""Generate all GlassSkin graphics from design tokens.

    .venv/bin/python tools/generate_assets.py

Writes into GlassSkin/images/. Files keep the JogglerSkin names where the Lua code
references them (drop-in replacements); new NowPlaying assets live in images/Modern/.
Icons come from Material Symbols Rounded (Apache 2.0), text from Roboto (OFL).
"""
from __future__ import annotations

import pathlib

import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = pathlib.Path(__file__).parent
SKIN = HERE.parent / "GlassSkin"
IMG = SKIN / "images"
SYM_TTF = HERE / "fonts-src" / "MaterialSymbolsRounded.ttf"
SYM_CP = {l.split()[0]: int(l.split()[1], 16)
          for l in (HERE / "fonts-src" / "MaterialSymbolsRounded.codepoints").read_text().splitlines()}

# ---- design tokens (keep in sync with GlassSkinApplet.lua) ----------
# "glass" look: translucent white surfaces over a dark aurora wallpaper
BG = (11, 11, 18, 255)               # wallpaper base / opaque fallback
SURFACE = (255, 255, 255, 22)        # glass: buttons, cards
SURFACE_2 = (255, 255, 255, 46)      # glass: pressed / tracks
GLASS_EDGE = (255, 255, 255, 40)     # 1px highlight border of glass elements
LINE = (255, 255, 255, 20)
POPUP = (24, 24, 34, 236)            # small popups (volume, toasts): nearly opaque dark glass
CM_GLASS = (30, 30, 38, 200)        # context menu panel: dark smoked glass over the frosted backdrop
TEXT = (245, 245, 247, 255)
TEXT_2 = (170, 170, 182, 255)
TEXT_3 = (110, 110, 124, 255)
ACCENT = (245, 245, 247, 255)        # Apple-like: white is the accent (play button, fills, active modes)
ACCENT_DARK = (196, 196, 204, 255)   # pressed state of white elements
ARTIST = (216, 216, 224, 255)        # NowPlaying artist line
ART_TILE = (32, 32, 40, 255)         # backdrop for transparent / non-square artwork
THUMB_R = 8                          # corner radius of list thumbnails
CLEAR = (0, 0, 0, 0)

SS = 4  # supersampling factor for anti-aliasing

written: list[str] = []


# ---- drawing helpers -------------------------------------------------------
class Draw:
    """Supersampled RGBA canvas; coordinates are in final pixels."""

    def __init__(self, w: int, h: int, fill=CLEAR):
        self.w, self.h = w, h
        self.im = Image.new("RGBA", (w * SS, h * SS), fill)
        self.d = ImageDraw.Draw(self.im)

    def rrect(self, x, y, w, h, r, fill):
        self.d.rounded_rectangle([x * SS, y * SS, (x + w) * SS - 1, (y + h) * SS - 1], radius=r * SS, fill=fill)
        return self

    def rect(self, x, y, w, h, fill):
        self.d.rectangle([x * SS, y * SS, (x + w) * SS - 1, (y + h) * SS - 1], fill=fill)
        return self

    def circle(self, cx, cy, r, fill):
        self.d.ellipse([(cx - r) * SS, (cy - r) * SS, (cx + r) * SS - 1, (cy + r) * SS - 1], fill=fill)
        return self

    def ring(self, cx, cy, r, width, fill):
        self.d.ellipse([(cx - r) * SS, (cy - r) * SS, (cx + r) * SS - 1, (cy + r) * SS - 1],
                       outline=fill, width=int(width * SS))
        return self

    def glyph(self, name, size, fill, cx=None, cy=None, filled=False, weight=400):
        cx = self.w / 2 if cx is None else cx
        cy = self.h / 2 if cy is None else cy
        f = ImageFont.truetype(str(SYM_TTF), int(size * SS))
        f.set_variation_by_axes([1 if filled else 0, 0, max(20, min(48, size)), weight])
        self.d.text((cx * SS, cy * SS), chr(SYM_CP[name]), font=f, fill=fill, anchor="mm")
        return self

    def text(self, s, size, fill, cx=None, cy=None, weight="Medium"):
        cx = self.w / 2 if cx is None else cx
        cy = self.h / 2 if cy is None else cy
        f = ImageFont.truetype(str(SKIN / "fonts" / f"Roboto-{weight}.ttf"), int(size * SS))
        self.d.text((cx * SS, cy * SS), s, font=f, fill=fill, anchor="mm")
        return self

    def image(self) -> Image.Image:
        return self.im.resize((self.w, self.h), Image.LANCZOS)

    def save(self, rel: str):
        save(self.image(), rel)


def save(im: Image.Image, rel: str):
    p = IMG / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    im.save(p, optimize=True)
    written.append(rel)


def solid(w, h, fill, rel):
    save(Image.new("RGBA", (w, h), fill), rel)


def nine_patch(prefix: str, w: int, h: int, draw_fn, corner: int, suffix: str = ""):
    """Render a full box with draw_fn(Draw) and slice it into Joggler-style 9-patch files:
    <prefix>{,_tl,_t,_tr,_r,_br,_b,_bl,_l}<suffix>.png"""
    d = Draw(w, h)
    draw_fn(d)
    im = d.image()
    c = corner
    parts = {
        "": (c, c, w - c, h - c),
        "_tl": (0, 0, c, c), "_t": (c, 0, w - c, c), "_tr": (w - c, 0, w, c),
        "_r": (w - c, c, w, h - c), "_br": (w - c, h - c, w, h), "_b": (c, h - c, w - c, h),
        "_bl": (0, h - c, c, h), "_l": (0, c, c, h - c),
    }
    for key, box in parts.items():
        save(im.crop(box), f"{prefix}{key}{suffix}.png")


def three_h(prefix_l: str, prefix_c: str, prefix_r: str, w: int, h: int, draw_fn, cap: int):
    """Horizontal 3-slice (left cap, repeatable middle, right cap)."""
    d = Draw(w, h)
    draw_fn(d)
    im = d.image()
    if prefix_l:
        save(im.crop((0, 0, cap, h)), prefix_l)
    save(im.crop((cap, 0, cap + 1, h)).resize((8, h)), prefix_c)
    if prefix_r:
        save(im.crop((w - cap, 0, w, h)), prefix_r)


def three_v(prefix_t: str, prefix_c: str, prefix_b: str, w: int, h: int, draw_fn, cap: int):
    d = Draw(w, h)
    draw_fn(d)
    im = d.image()
    save(im.crop((0, 0, w, cap)), prefix_t)
    save(im.crop((0, cap, w, cap + 1)).resize((w, 8)), prefix_c)
    save(im.crop((0, h - cap, w, h)), prefix_b)


# ---- wallpaper / glass -----------------------------------------------------------
W, H = 800, 480

# NowPlaying geometry (must match GlassSkinApplet.lua)
NP_ART = (28, 88, 360)                       # x, y, size
NP_ART_R = 14
ARTONLY_ART = ((W - H) // 2, 0, H)
ARTONLY_R = 0


def glass_rrect(d: "Draw", x, y, w, h, r, fill=SURFACE, edge=GLASS_EDGE):
    """Translucent rounded rect with a 1px light border (glass)."""
    d.rrect(x, y, w, h, r, edge)
    d.rrect(x + 1, y + 1, w - 2, h - 2, max(0, r - 1), CLEAR)
    # PIL draws over (not blends), so paint the fill as a separate pass
    d.rrect(x + 1, y + 1, w - 2, h - 2, max(0, r - 1), fill)


def wallpaper() -> Image.Image:
    """Neutral graphite background, used when no artwork is available (nothing playing).
    While music plays, the background is the blurred cover (computed in Lua)."""
    top, bottom = (34, 34, 40), (12, 12, 16)
    im = Image.new("RGB", (W, H))
    for yy in range(H):
        t = yy / (H - 1)
        im.paste(tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)), (0, yy, W, yy + 1))
    # dithering noise against banding on the 7" panel
    noise = Image.effect_noise((W, H), 4).convert("RGB")
    return Image.blend(im, ImageChops.add(im, noise, scale=1, offset=-128), 0.4)


def menu_overlay() -> Image.Image:
    """Dim layer over the blurred cover for menus / lists (stronger than NowPlaying)."""
    return Image.new("RGBA", (W, H), (0, 0, 0, 140))


def np_overlay() -> Image.Image:
    """RGBA overlay for NowPlaying, composited over the (blurred artwork or static) background:
    dim layer and a soft shadow under the artwork. The rounded artwork
    corners are computed at runtime in Lua (see _roundArtwork) from the real background."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 96))                       # dim for readability
    x, y, s = NP_ART
    sh = Image.new("RGBA", (W, H), CLEAR)
    ImageDraw.Draw(sh).rounded_rectangle([x + 4, y + 14, x + s - 4, y + s + 12], NP_ART_R, fill=(0, 0, 0, 150))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(18)))
    # no card behind the metadata/controls: like Apple Music they sit directly on the blurred
    # background, aligned with the artwork's top and bottom edge
    return im


def _place(tile: Image.Image, x: int, y: int) -> Image.Image:
    canvas = Image.new("RGBA", (W, H), CLEAR)
    canvas.paste(tile, (x, y))
    return canvas


def backgrounds():
    wall = wallpaper()
    save(wall, "Modern/wall.png")
    save(menu_overlay(), "Modern/menu_overlay.png")
    overlay = np_overlay()
    save(overlay, "Modern/np_overlay.png")
    # static NowPlaying background (used until/unless the blurred artwork is available)
    save(Image.alpha_composite(wall.convert("RGBA"), overlay).convert("RGB"), "Modern/wall_np.png")



# ---- titlebar ----------------------------------------------------------------
TITLE_H = 56


def titlebar():
    solid(8, TITLE_H, (255, 255, 255, 8), "Titlebar/titlebar.png")
    solid(8, 1, LINE, "Titlebar/titlebar_shadow.png")
    # help-text dropdown background (used by item_blank)
    solid(8, 8, SURFACE, "Titlebar/tbar_dropdwn_bkrgd.png")

    # title buttons: glass circle (normal) / brighter glass (pressed)
    def btn(fill):
        return lambda d: glass_rrect(d, 0, 0, 56, 56, 24, fill)
    nine_patch("Buttons/button_titlebar", 56, 56, btn(SURFACE), 24)
    nine_patch("Buttons/button_titlebar", 56, 56, btn(SURFACE_2), 24, suffix="_press")

    # title button icons (drawn on top of the circle)
    icons = {
        "icon_back_button_tb": ("arrow_back_ios_new", TEXT),
        "icon_close_button_tb": ("close", TEXT),
        "icon_home_button_tb": ("home", TEXT),
        "icon_help_button_tb": ("help", TEXT),
        "icon_power_button_tb": ("power_settings_new", TEXT),
        "icon_nplay_button_tb": ("graphic_eq", ACCENT),
        "icon_nplay_list_tb": ("queue_music", ACCENT),
        "icon_more_tb": ("more_horiz", TEXT),
        "icon_more_info_tb": ("info", TEXT),
    }
    for fn, (g, col) in icons.items():
        Draw(40, 40).glyph(g, 22, col, weight=500).save(f"Icons/{fn}.png")


# ---- lists -------------------------------------------------------------------
def lists():
    # divider: 9-patch with only bottom row (inset 16px both sides)
    solid(16, 1, CLEAR, "Modern/div_bl.png")
    solid(16, 1, CLEAR, "Modern/div_br.png")
    solid(8, 1, LINE, "Modern/div_b.png")

    # selected / pressed row: rounded card with 4px vertical, 8px horizontal margin
    def card(fill):
        return lambda d: d.rrect(8, 3, 64 - 16, 64 - 6, 14, fill)
    nine_patch("Modern/row_sel", 64, 64, card(SURFACE), 22)
    nine_patch("Modern/row_press", 64, 64, card(SURFACE_2), 22)
    nine_patch("Modern/grid_press", 64, 64, lambda d: d.rrect(6, 6, 52, 52, 20, SURFACE_2), 28)

    # chevron + check + misc list indicators
    # chevron flush right in its box: ends on the same line as values and checkboxes
    Draw(28, 28).glyph("chevron_right", 26, TEXT_3, cx=21).save("Icons/selection_right_5line.png")
    Draw(28, 28).glyph("check", 26, ACCENT, weight=600).save("Icons/icon_check_5line.png")
    Draw(28, 32).glyph("play_arrow", 26, TEXT_2, filled=True).save("Icons/selection_play_3line_on.png")
    Draw(28, 32).glyph("add", 26, TEXT_2).save("Icons/selection_add_3line_on.png")
    Draw(28, 32).glyph("graphic_eq", 24, ACCENT).save("Icons/icon_nplay_3line_off.png")
    Draw(28, 32).glyph("graphic_eq", 24, ACCENT).save("Icons/icon_nplay_3line_sel.png")
    Draw(34, 34).glyph("favorite", 24, ACCENT, filled=True).save("Icons/icon_toolbar_fav.png")
    Draw(34, 34).glyph("favorite", 22, ACCENT, filled=True).save("Icons/icon_badge_fav.png")
    Draw(34, 34).glyph("add_circle", 22, ACCENT, filled=True).save("Icons/icon_badge_add.png")

    # checkbox / radio (26px)
    Draw(28, 28).rrect(3, 3, 22, 22, 6, TEXT_3).rrect(5, 5, 18, 18, 4, BG).save("Icons/checkbox_off.png")
    Draw(28, 28).rrect(3, 3, 22, 22, 6, ACCENT).glyph("check", 20, BG, weight=700).save("Icons/checkbox_on.png")
    Draw(28, 28).ring(14, 14, 11, 2, TEXT_3).save("Icons/radiobutton_off.png")
    Draw(28, 28).ring(14, 14, 11, 2, ACCENT).circle(14, 14, 6, ACCENT).save("Icons/radiobutton_on.png")

    # scrollbar: 12px wide, 4px pill on the right
    three_v("Scroll_Bar/scrollbar_bkgrd_t.png", "Scroll_Bar/scrollbar_bkgrd.png", "Scroll_Bar/scrollbar_bkgrd_b.png",
            12, 40, lambda d: None, 6)
    three_v("Scroll_Bar/scrollbar_body_t.png", "Scroll_Bar/scrollbar_body.png", "Scroll_Bar/scrollbar_body_b.png",
            12, 40, lambda d: d.rrect(5, 2, 4, 36, 2, SURFACE_2), 6)


# ---- sliders -------------------------------------------------------------------
BAR_H = 24       # slider content height
TRACK = 6        # visible line thickness


def sliders():
    def track(fill, h=BAR_H):
        return lambda d: d.rrect(0, (h - TRACK) // 2, 60, TRACK, TRACK // 2, fill)

    # song progress (Apple Music style): thicker rounded bar, no knob, so it never looks like
    # the volume slider. Fill = 3-slice with rounded ends.
    PT = 8

    def ptrack(fill):
        return lambda d: d.rrect(0, (BAR_H - PT) // 2, 60, PT, PT // 2, fill)
    sp = "Song_Progress_Bar/SP_Bar_Touch/tch_progressbar"
    three_h(f"{sp}_bkgrd_l.png", f"{sp}_bkgrd.png", f"{sp}_bkgrd_r.png", 60, BAR_H, ptrack(SURFACE_2), PT // 2)
    three_h(f"{sp}_fill_l.png", f"{sp}_fill.png", f"{sp}_fill_r.png", 60, BAR_H, ptrack(ACCENT_DARK), PT // 2)
    # disabled (e.g. stream without duration): grey fill
    rp = "Song_Progress_Bar/SP_Bar_Remote/rem_progressbar"
    three_h(f"{rp}_fill_l.png", f"{rp}_fill.png", f"{rp}_fill_r.png", 60, BAR_H, ptrack(TEXT_3), PT // 2)

    # volume / settings sliders: 48px tall content. The knob ("pill") is a 40x48 touch target
    # because NowPlaying only lets you drag the volume by its knob (pillDragOnly).
    VH, KW, INSET = 48, 40, 17

    def vtrack(fill):
        return lambda d: d.rrect(INSET, (VH - TRACK) // 2, 120 - 2 * INSET, TRACK, TRACK // 2, fill)
    three_h("Touch_Toolbar/tch_volumebar_bkgrd_l.png", "Touch_Toolbar/tch_volumebar_bkgrd.png",
            "Touch_Toolbar/tch_volumebar_bkgrd_r.png", 120, VH, vtrack(SURFACE_2), KW // 2)
    three_h("UNOFFICIAL/tch_volumebar_fill_l.png", "UNOFFICIAL/tch_volumebar_fill.png", None,
            120, VH, vtrack(ACCENT), KW // 2)
    Draw(KW, VH).rrect(0, (VH - TRACK) // 2, KW // 2, TRACK, 0, ACCENT).save("UNOFFICIAL/tch_volumebar_fill_r.png")
    # jive_slider.c places the pill at fillEnd - (leftCap + rightCap) = fillEnd - 60, so the knob
    # circle sits at x=40 of a 60px wide pill (touch target 60x48)
    Draw(KW // 2 + KW, VH).circle(KW, VH / 2, 11, TEXT).save("Touch_Toolbar/tch_volume_slider.png")

    # popup volume bar (fill only, drawn over the same background)
    three_h("Touch_Toolbar/tch_volumebar_fill_l.png", "Touch_Toolbar/tch_volumebar_fill.png", None,
            120, VH, vtrack(ACCENT), KW // 2)
    Draw(KW, VH).rrect(0, (VH - TRACK) // 2, KW // 2, TRACK, TRACK // 2, ACCENT) \
        .save("Touch_Toolbar/tch_volumebar_fill_r.png")

    # alert / update progress bar
    solid(8, 12, CLEAR, "Alerts/alert_progress_bar_bkgrd.png")
    solid(8, 12, ACCENT, "Alerts/alert_progress_bar_body.png")

    # visualizer progress (thin)
    three_h("UNOFFICIAL/viz_progress_fill_l.png", "UNOFFICIAL/viz_progress_fill.png",
            "UNOFFICIAL/viz_progress_fill_r.png", 60, 15, lambda d: d.rrect(0, 6, 60, 3, 1, ACCENT), 2)
    Draw(16, 15).circle(8, 7.5, 6, TEXT).save("UNOFFICIAL/viz_progress_slider.png")


# ---- toolbars (brightness / settings slider groups) -----------------------------
def toolbars():
    solid(8, 72, BG, "Touch_Toolbar/toolbar_tch_bkgrd.png")
    solid(8, 56, BG, "Touch_Toolbar/toolbar_lrg.png")
    solid(2, 36, CLEAR, "Touch_Toolbar/toolbar_divider.png")
    for fn, g in {"icon_toolbar_vol_down": "volume_down", "icon_toolbar_vol_up": "volume_up",
                  "icon_toolbar_minus": "remove", "icon_toolbar_plus": "add",
                  "icon_toolbar_brightness_down": "brightness_5", "icon_toolbar_brightness_up": "brightness_7"}.items():
        Draw(48, 48).glyph(g, 28, TEXT).save(f"Icons/{fn}.png")
        Draw(48, 48).glyph(g, 28, TEXT_3).save(f"Icons/{fn}_dis.png")
    # generic rounded pressed highlight (slider buttons)
    Draw(48, 48).rrect(2, 2, 44, 44, 12, SURFACE_2).save("Buttons/keyboard_button_press.png")


# ---- on-screen keyboard -------------------------------------------------------------
KEY_GAP = 3        # transparent margin per side -> 6px between neighbouring keys
KEY_R = 10


def keyboard():
    """Separate rounded glass keys (iOS-like). Every key position uses the same 9-patch; the
    gaps between keys come from the transparent margin of the tiles."""
    def key(fill, edge=GLASS_EDGE):
        return lambda d: glass_rrect(d, KEY_GAP, KEY_GAP, 48 - 2 * KEY_GAP, 48 - 2 * KEY_GAP, KEY_R, fill, edge)

    c = KEY_GAP + KEY_R + 1
    nine_patch("Modern/key", 48, 48, key((255, 255, 255, 40)), c)              # letters, space
    nine_patch("Modern/key_action", 48, 48, key((255, 255, 255, 16)), c)       # shift, 123, arrows
    nine_patch("Modern/key_press", 48, 48, key((255, 255, 255, 96)), c)
    nine_patch("Modern/key_done", 48, 48, key(ACCENT, ACCENT), c)              # "done": white
    nine_patch("Modern/key_done_press", 48, 48, key(ACCENT_DARK, ACCENT_DARK), c)

    # text field
    nine_patch("Modern/field", 48, 48,
               lambda d: glass_rrect(d, KEY_GAP, KEY_GAP, 42, 42, 12, (255, 255, 255, 30)), c + 2)
    Draw(2, 24).rect(0, 0, 2, 24, ACCENT).save("Text_Entry/Keyboard_Touch/tch_cursor.png")

    # delete key
    glass = lambda fill: (lambda d: glass_rrect(d, KEY_GAP, KEY_GAP, 96 - 2 * KEY_GAP, 66 - 2 * KEY_GAP, 12, fill))
    # (sits inside the text field: no background, only a highlight while pressed)
    d = Draw(96, 66)
    glass((255, 255, 255, 60))(d)
    d.save("Buttons/button_delete_text_entry_press.png")
    Draw(68, 38).glyph("backspace", 36, TEXT).save("Icons/icon_delete_tch_text_entry.png")

    Draw(44, 44).glyph("shift", 40, TEXT).save("Icons/icon_shift_off.png")
    Draw(44, 44).glyph("shift", 40, TEXT, filled=True).save("Icons/icon_shift_on.png")
    Draw(44, 44).glyph("chevron_left", 42, TEXT).save("Icons/icon_arrow_left.png")
    Draw(44, 44).glyph("chevron_right", 42, TEXT).save("Icons/icon_arrow_right.png")


# ---- time picker (alarm) ---------------------------------------------------------------
# Geometry must match GlassSkinApplet.lua (s.input_time_* / s.time_input_*): columns start at
# x=218 (12h: hour, minute, AM/PM) or x=280 (24h: hour, minute); 5 rows of 80px lie exactly on
# the card (12px below the title bar).
PICKER_H = H - TITLE_H                   # background images cover everything below the title
PICKER_SEL_H = 80


def time_picker():
    """iOS-like wheel: one glass card per layout + a brighter selection band."""
    for name, x0, x1 in (("tch_multi_char_bkgrd_3c", 200, 600), ("tch_multi_char_bkgrd_2c", 262, 536)):
        d = Draw(W, PICKER_H)
        glass_rrect(d, x0, 12, x1 - x0, PICKER_H - 24, 24, (255, 255, 255, 12))
        d.save(f"Multi_Character_Entry/{name}.png")
    for name, w in (("menu_box_fixed", 370), ("menu_box_fixed_2c", 242)):
        d = Draw(w, PICKER_SEL_H)
        glass_rrect(d, 0, 0, w, PICKER_SEL_H, 16, (255, 255, 255, 34), (255, 255, 255, 56))
        d.save(f"Multi_Character_Entry/{name}.png")

    # fade above the digits, clipped to the card: rows fade out with their distance from the
    # selection band (Jivelite shows no "selected" style in touch mode, so this marks the band)
    band_top = 12 + 2 * PICKER_SEL_H     # middle of the 5 wheel rows, which start on the card (y=12)
    band_bot = band_top + PICKER_SEL_H
    ramp = Image.new("L", (1, PICKER_H), 0)
    for y in range(PICKER_H):
        dist = band_top - y if y < band_top else (y - band_bot if y >= band_bot else 0)
        ramp.putpixel((0, y), 0 if dist <= 0 else int(min(165, 45 + dist)))  # neighbours ~-35%, outer rows ~-60%
    ramp = ramp.resize((W, PICKER_H))
    for name, x0, x1 in (("time_fade_3c", 200, 600), ("time_fade_2c", 262, 536)):
        card = Draw(W, PICKER_H)
        card.rrect(x0, 12, x1 - x0, PICKER_H - 24, 24, (255, 255, 255, 255))
        mask = ImageChops.multiply(ramp, card.image().split()[3])
        fade = Image.new("RGBA", (W, PICKER_H), (BG[0], BG[1], BG[2], 0))
        fade.putalpha(mask)
        save(fade, f"Multi_Character_Entry/{name}.png")


# ---- now playing controls ---------------------------------------------------------
def nowplaying():
    W = 64

    def ctrl(name, glyph, size, col, filled=True, w=W, h=72):
        Draw(w, h).glyph(glyph, size, col, filled=filled).save(f"Modern/np_{name}.png")

    # Apple Music feel: bare white glyphs, no button plates; double-triangle skip buttons
    ctrl("prev", "fast_rewind", 56, TEXT, filled=True)
    ctrl("next", "fast_forward", 56, TEXT, filled=True)
    # dimmed states are translucent white (not opaque grey) so they take on the tint of the
    # blurred cover behind them instead of looking muddy
    NP_DIM = (255, 255, 255, 150)       # shuffle / repeat off
    NP_DIS = (255, 255, 255, 64)        # unavailable (e.g. "next" on the last track)
    ctrl("prev_dis", "fast_rewind", 56, NP_DIS, filled=True)
    ctrl("next_dis", "fast_forward", 56, NP_DIS, filled=True)

    # shuffle / repeat: dimmed when off; when on white on a soft glass square (like Apple Music)
    def mode(name, glyph, on, col):
        d = Draw(W, 72)
        if on:
            d.rrect(W / 2 - 22, 36 - 22, 44, 44, 12, SURFACE_2)
        d.glyph(glyph, 30, col, weight=500).save(f"Modern/np_{name}.png")

    for state, col, on in (("off", NP_DIM, False), ("on", TEXT, True), ("dis", NP_DIS, False)):
        mode(f"shuffle_{state}", "shuffle", on, col)
        mode(f"repeat_{state}", "repeat", on, col)
    mode("shuffle_album", "shuffle_on", True, TEXT)
    mode("repeat_song", "repeat_one", True, TEXT)
    ctrl("thumbup", "thumb_up", 28, TEXT_2)
    ctrl("thumbdown", "thumb_down", 28, TEXT_2)
    ctrl("thumbup_dis", "thumb_up", 28, TEXT_3)
    ctrl("thumbdown_dis", "thumb_down", 28, TEXT_3)
    ctrl("love_on", "favorite", 28, ACCENT)
    ctrl("love_off", "favorite", 28, TEXT_3, filled=False)

    # big bare play / pause glyph (88x72 widget); pressed: soft glass circle behind it
    for name, g in (("play", "play_arrow"), ("pause", "pause")):
        Draw(88, 72).glyph(g, 76, TEXT, cx=44, cy=36, filled=True).save(f"Modern/np_{name}.png")
        d = Draw(88, 72).circle(44, 36, 35, SURFACE_2)
        d.glyph(g, 76, ACCENT_DARK, cx=44, cy=36, filled=True)
        d.save(f"Modern/np_{name}_press.png")

    # volume row icons
    # volume row: speaker icons act as -/+ buttons left and right of the slider
    Draw(44, 48).glyph("volume_down", 26, TEXT_2, filled=True).save("Modern/np_vol_down.png")
    Draw(44, 48).glyph("volume_up", 26, TEXT_2, filled=True).save("Modern/np_vol_up.png")

    # round pressed highlight for transport buttons (9-patch, 24px corners)
    nine_patch("Modern/btn_press", 56, 56, lambda d: d.rrect(0, 0, 56, 56, 24, SURFACE_2), 24)

    # artwork placeholder (no cover)
    for size, rel in ((360, "Modern/noart_np.png"), (190, "UNOFFICIAL/icon_album_noartwork_190.png"),
                      (172, "UNOFFICIAL/album_noartwork_184.png")):
        Draw(size, size).rrect(0, 0, size, size, 12, SURFACE).glyph("album", size * 0.4, TEXT_3).save(rel)
    Draw(64, 64).rrect(0, 0, 64, 64, 8, SURFACE).glyph("album", 30, TEXT_3).save("UNOFFICIAL/menu_album_noartwork_64.png")


# ---- home menu icons ------------------------------------------------------------
HOME_ICONS = {
    "SB1n2": "speaker", "SB3": "speaker", "alarm": "alarm", "album_noart": "album", "baby": "radio",
    "blank": None, "boom": "speaker", "choose_player": "speaker_group", "controller": "settings_remote",
    "device_SDcard": "sd_card", "device_USB": "usb", "digital_inputs": "input", "eject": "eject",
    "ethernet": "lan", "fab4": "tablet", "favorites": "favorite", "firmware_update": "system_update",
    "folder": "folder", "help": "help", "image_viewer": "image", "internet_radio": "radio",
    "iradio_noart": "radio", "linein": "settings_input_component", "loading": "hourglass_empty",
    "ml_albums": "album", "ml_artist": "person", "ml_folder": "folder", "ml_genres": "category",
    "ml_new_music": "new_releases", "ml_other_library": "library_books", "ml_playlist": "queue_music",
    "ml_random": "casino", "ml_search": "search", "ml_songs": "music_note", "ml_years": "calendar_month",
    "my_apps": "apps", "mymusic": "library_music", "nature_sounds": "forest", "nowplaying": "graphic_eq",
    "playlist_clear": "playlist_remove", "playlist_noart": "queue_music", "playlist_save": "playlist_add",
    "power_off": "power_settings_new", "receiver": "speaker", "region_americas": "public",
    "region_other": "public", "restart": "restart_alt", "settings": "settings", "settings_adv": "tune",
    "settings_audio": "graphic_eq", "settings_brightness": "brightness_6", "settings_home": "home",
    "settings_name": "badge", "settings_pcp": "memory", "settings_plugin": "extension",
    "settings_repeat": "repeat", "settings_screen": "desktop_windows", "settings_shuffle": "shuffle",
    "settings_sleep": "bedtime", "slimp3": "speaker", "softsqueeze": "computer", "squeezeplay": "computer",
    "staffpicks": "star", "sync": "sync", "transporter": "speaker", "tunein": "radio",
    "tunein_url": "link", "tutorial": "school", "verify": "verified", "wireless": "wifi",
    # replacements for icons sent by the server (see SERVER_ICON_MAP in Lua)
    "ml_composers": "piano", "podcasts": "podcasts", "radio_local": "location_on",
    "radio_music": "music_note", "radio_news": "newspaper", "radio_presets": "star",
    "radio_sports": "sports_soccer", "radio_talk": "record_voice_over", "radio_world": "public",
    "dstm": "all_inclusive", "remote_library": "lan", "sounds": "spa",
}
HOME_SIZE = 48
GRID_SIZE = 136       # home screen grid (GlassSkinGrid)


def app_tile(size: int) -> Image.Image:
    """Glass icon tile: translucent white with a 1px light edge (symbol is drawn on top in white)."""
    d = Draw(size, size)
    glass_rrect(d, 2, 2, size - 4, size - 4, max(12, size // 4), (255, 255, 255, 30), (255, 255, 255, 52))
    return d.im


def home_icons():
    for name, g in HOME_ICONS.items():
        d = Draw(HOME_SIZE, HOME_SIZE)
        if g:
            d.im.alpha_composite(app_tile(HOME_SIZE))
            d.glyph(g, 26, TEXT, filled=True)
        d.save(f"IconsResized/icon_{name}_touch.png")
        if g:
            d = Draw(GRID_SIZE, GRID_SIZE)
            d.im.alpha_composite(app_tile(GRID_SIZE))
            d.glyph(g, 68, TEXT, filled=True)
            d.save(f"IconsResized/icon_{name}_grid.png")
    # larger no-art variants referenced by name
    for size in (143, 180):
        Draw(size, size).rrect(0, 0, size, size, 12, SURFACE).glyph("album", size * 0.4, TEXT_3) \
            .save(f"IconsResized/icon_album_noart_{size}.png")
    d = Draw(134, 134)
    glass_rrect(d, 0, 0, 134, 134, 24, (255, 255, 255, 30), (255, 255, 255, 52))
    d.glyph("settings_input_component", 60, TEXT, filled=True).save("IconsResized/icon_linein_134.png")
    # wireless strength indicators on the right side of menus
    for i, g in enumerate(["signal_wifi_0_bar", "network_wifi_1_bar", "network_wifi_2_bar",
                           "network_wifi_3_bar", "signal_wifi_4_bar"]):
        Draw(32, 45).glyph(g, 24, TEXT_2, filled=True).save(f"Icons/icon_wireless_{i}.png")


# ---- popups / context menu ----------------------------------------------------------
def popups():
    # context menu panel: rounded surface with 12px outer margin
    # context menus sit on a blurred, darkened snapshot of the screen (Artwork.lua
    # _frostedCapture), so the panel itself can be light translucent glass like iOS menus
    nine_patch("Popup_Menu/cm_popup_box", 96, 96, lambda d: glass_rrect(d, 0, 0, 96, 96, 28, CM_GLASS), 30)
    # close button: one fixed-size image (a nine-patch circle squeezed into the small title
    # button left a cross-shaped seam)
    for suffix, fill in (("", SURFACE), ("_press", SURFACE_2)):
        d = Draw(40, 40)
        glass_rrect(d, 2, 2, 36, 36, 18, fill)
        d.glyph("close", 20, TEXT, weight=600).save(f"Popup_Menu/cm_close{suffix}.png")
    # context menu pressed item
    nine_patch("Popup_Menu/button_cm", 48, 48, lambda d: d.rrect(4, 2, 40, 44, 12, SURFACE_2), 16, suffix="_press")
    # small centred popup (volume, play/pause toast ...)
    nine_patch("Popup_Menu/popup_box", 96, 96, lambda d: glass_rrect(d, 0, 0, 96, 96, 24, POPUP), 26)
    solid(8, 1, LINE, "Popup_Menu/cm_titlebar_divider.png")

    # big popup icons (146x134)
    pops = {
        "play": ("play_arrow", True), "pause": ("pause", True), "stop": ("stop", True),
        "fwd": ("skip_next", True), "rew": ("skip_previous", True), "power": ("power_settings_new", False),
        "alarm": ("alarm", False), "repeat": ("repeat", False), "repeat_off": ("repeat", False),
        "repeat_song": ("repeat_one", False), "shuffle": ("shuffle", False), "shuffle_off": ("shuffle", False),
        "shuffle_album": ("shuffle_on", False), "volume_bar": ("volume_up", True),
        "volume_mute": ("volume_off", True), "mode_playlist": ("queue_music", False),
        "skip_limit": ("block", False), "sleep_off": ("bedtime_off", False),
    }
    for name, (g, filled) in pops.items():
        col = TEXT_3 if name.endswith("_off") else ACCENT
        Draw(146, 134).glyph(g, 80, col, filled=filled).save(f"Icons/icon_popup_box_{name}.png")
    for mins in (15, 30, 45, 60, 90):
        d = Draw(146, 134).glyph("bedtime", 64, ACCENT, cy=52, filled=True)
        d.text(f"{mins} min", 22, TEXT, cy=112)
        d.save(f"Icons/icon_popup_box_sleep_{mins}.png")

    # alarm popup header (SlimBrowser alarm preview)
    Draw(34, 34).glyph("alarm", 30, TEXT, filled=True).save("Icons/icon_alarm.png")
    # image viewer: placeholder while a photo loads
    d = Draw(244, 132)
    glass_rrect(d, 0, 0, 244, 132, 20, SURFACE)
    d.glyph("photo_library", 56, TEXT_2).save("Icons/image_viewer_loading.png")


# ---- spinners ----------------------------------------------------------------------
def spinners():
    for frame_w, h, rel, r, width in ((120, 100, "Alerts/wifi_connecting.png", 22, 5),
                                      (26, 26, "Alerts/wifi_connecting_sm.png", 9, 2.5),
                                      (32, 32, "Alerts/wifi_connecting_med.png", 11, 3)):
        frames = 8
        d = Draw(frame_w * frames, h)
        for i in range(frames):
            cx, cy = i * frame_w + frame_w / 2, h / 2
            d.ring(cx, cy, r, width, SURFACE_2)
            start = i * 45
            d.d.arc([(cx - r) * SS, (cy - r) * SS, (cx + r) * SS - 1, (cy + r) * SS - 1],
                    start - 90, start + 30, fill=ACCENT, width=int(width * SS))
        d.save(rel)
    Draw(120, 100).circle(60, 50, 34, ACCENT).glyph("check", 44, BG, cx=60, cy=50, weight=700) \
        .save("Alerts/connecting_success_icon.png")
    Draw(120, 100).glyph("lock", 64, TEXT, filled=True).save("Alerts/popup_locked_icon.png")


def lua_tokens():
    """Writes GlassSkin/Tokens.lua so Lua and the graphics share one set of design tokens."""
    def rgb(c):
        return "{ 0x%02X, 0x%02X, 0x%02X }" % c[:3]
    x, y, size = NP_ART
    lines = [
        "-- GENERATED by tools/generate_assets.py - do not edit, change the generator instead.",
        "return {",
        f"\tTEXT = {rgb(TEXT)},",
        f"\tTEXT_2 = {rgb(TEXT_2)},",
        f"\tTEXT_3 = {rgb(TEXT_3)},",
        f"\tACCENT = {rgb(ACCENT)},",
        f"\tARTIST = {rgb(ARTIST)},",
        f"\tBG = {rgb(BG)},",
        f"\tART_TILE = {rgb(ART_TILE)},",
        f"\tTITLE_HEIGHT = {TITLE_H},",
        f"\tNP_ART_X = {x},",
        f"\tNP_ART_Y = {y},",
        f"\tNP_ART_SIZE = {size},",
        f"\tNP_ART_RADIUS = {NP_ART_R},",
        f"\tTHUMB_RADIUS = {THUMB_R},",
        "}",
        "",
    ]
    (SKIN / "Tokens.lua").write_text("\n".join(lines))


def main():
    lua_tokens()
    backgrounds()
    titlebar()
    lists()
    sliders()
    toolbars()
    keyboard()
    time_picker()
    nowplaying()
    home_icons()
    popups()
    spinners()
    print(f"{len(written)} files written to {IMG}")


if __name__ == "__main__":
    main()
