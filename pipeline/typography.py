"""Typeset what the asset set does not ship: the front typography and the back print."""
from __future__ import annotations

import os
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

GOLD = (244, 208, 135, 255)
CREAM = (255, 241, 206, 255)
INK = (16, 21, 27, 220)
#: The back print is designed on this canvas (in design units) and scaled to the card's art size.
DESIGN = (1024, 1536)
SUPERSAMPLE = 2
MISSING = "\uffff"  # in no font → drawn as its .notdef glyph


def front(card, size):
    """Title block, rule lines and tagline of the front, scaled from the 1024×1536 design to `size`."""
    width, height = size
    cfg = card.text
    font = _front_font(card)
    im = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    sx = width / DESIGN[0]
    sy = height / DESIGN[1]

    def txt(x, y, value, px, anchor="la", fill=CREAM, max_width=850):
        px = max(8, round(px * sx))
        f = ImageFont.truetype(font, px)
        while d.textbbox((0, 0), value, font=f)[2] > max_width * sx and px > 10:
            px -= 1
            f = ImageFont.truetype(font, px)
        d.text((x * sx, y * sy), value, font=f, fill=fill, anchor=anchor, stroke_width=max(1, round(sx)), stroke_fill=INK)

    def line(y):
        d.line((70 * sx, y * sy, 954 * sx, y * sy), fill=GOLD, width=max(1, round(2 * sx)))

    txt(72, 49, cfg.get("subtitle", ""), 25, fill=GOLD)
    txt(72, 87, cfg.get("title", ""), 88, max_width=875)
    txt(76, 195, cfg.get("collection", ""), 22, fill=GOLD)
    line(245)
    line(1280)
    txt(512, 1300, cfg.get("tagline", ""), 31, anchor="ma", fill=GOLD)
    txt(512, 1346, cfg.get("technique", ""), 69, anchor="ma")
    txt(72, 1467, cfg.get("edition", ""), 20, fill=GOLD)
    txt(950, 1467, "HOLOGRAPHIC", 18, anchor="ra", fill=GOLD, max_width=380)
    return im


BACK_DARK, BACK_SOFT = 255, 149  # ink density: solid for the wordmark and title, lighter for the edition line


def back_print(card, size):
    """The back print as an *ink mask*: white glyphs whose alpha is the ink density.

    Paper and ink colours belong to the effect (every effect can restyle the back), so the model only stores
    where the ink goes.
    """
    k = SUPERSAMPLE
    im = Image.new("RGBA", (DESIGN[0] * k, DESIGN[1] * k), (255, 255, 255, 0))
    d = ImageDraw.Draw(im)
    left, baseline, row_height, max_width = 86, 670, 88, 850
    solid, soft = (255, 255, 255, BACK_DARK), (255, 255, 255, BACK_SOFT)

    d.text((left * k, 118 * k), "HOLO CARD STUDIO", font=_font(card, "HOLO CARD STUDIO", 26, "latin"), fill=solid, anchor="ls")
    title = _font(card, card.title, 82, "latin", "cjk", "serif")
    for row, line in enumerate(_wrap(card.title.upper(), title, max_width * k)):
        d.text((left * k, (baseline + row * row_height) * k), line, font=title, fill=solid, anchor="ls")
    d.text((left * k, 1418 * k), "EDITION " + card.edition, font=_font(card, "EDITION", 21, "latin"), fill=soft, anchor="ls")
    return im.resize(size, Image.Resampling.LANCZOS)


def _wrap(text, font, max_width):
    """Word-wrap with a real measurement; a single word that is too wide is left on its own line."""
    lines, line = [], ""
    for word in re.split(r"\s+", text.strip()):
        if not word:
            continue
        probe = f"{line} {word}" if line else word
        if line and font.getlength(probe) > max_width:
            lines.append(line)
            line = word
        else:
            line = probe
    if line:
        lines.append(line)
    return lines


def _font_files(card):
    """Candidate font files per family. A font declared in card.json always comes first."""
    win = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    mac = Path("/System/Library/Fonts")
    declared = (Path(card.font),) if card.font else ()
    return {
        family: [declared[0], *map(Path, files)] if declared else list(map(Path, files))
        for family, files in (
            ("latin", (
                win / "arialbd.ttf",
                mac / "Supplemental/Arial Bold.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                "/usr/share/fonts/truetype/msttcorefonts/arialbd.ttf",
            )),
            ("cjk", (
                win / "msyhbd.ttc",
                mac / "PingFang.ttc",
                "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
                "/usr/share/fonts/opentype/noto/NotoSansCJKsc-Bold.otf",
                "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
                "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
            )),
            ("serif", (
                win / "simkai.ttf",
                mac / "STHeiti Light.ttc",
                "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
                "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
            )),
        )
    }


def _front_font(card):
    """First available serif font: the declared one, then one CJK-capable font per platform."""
    found = next((file for file in _font_files(card)["serif"] if file.is_file()), None)
    if not found:
        raise RuntimeError("No font for the front typography: set 'font' in card.json to an installed font file with glyph coverage")
    return str(found)


def _font(card, text, px, *families):
    """A font that can draw every character of `text`, searched through `families` in order."""
    for family in families:
        for file in _font_files(card)[family]:
            if file.is_file():
                font = ImageFont.truetype(str(file), px * SUPERSAMPLE)
                if _covers(font, text):
                    return font
    raise RuntimeError(f"No installed font can draw {text!r}: set 'font' in card.json to a font file that covers it")


def _covers(font, text):
    """True when the font draws every character itself — none falls back to its empty .notdef box."""
    def drawn(char):
        im = Image.new("L", (font.size * 2, font.size * 2), 0)
        ImageDraw.Draw(im).text((font.size // 2, font.size), char, font=font, fill=255, anchor="ls")
        return im.tobytes()

    blank = drawn(MISSING)
    return all(char.isspace() or drawn(char) != blank for char in text)
