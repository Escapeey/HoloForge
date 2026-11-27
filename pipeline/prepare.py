"""Turn the files in ``source/`` into the registered layers a model is made of.

Five layers always come out, all the size of the background: ``subject``, ``background``, ``text``, ``lineart``
and ``back``; a sixth, ``frame``, only when the asset set ships one. Where each one comes from is decided in
``card.json`` (see ``pipeline.card``); this module only knows how to read, convert and derive pixels.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageChops, ImageFilter, ImageOps

from . import typography


class LayerError(ValueError):
    """A source file cannot be turned into the layer it is meant to be."""


def read(path):
    """Load an image fully, so the file is not kept open."""
    with Image.open(path) as im:
        im.load()
        return im


def prepare(card, out_dir, log=None) -> dict:
    """Write ``<out_dir>/<layer>.png`` for every layer; returns their paths."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    say = log or (lambda message: None)
    background = _background(card)
    size = background.size
    subject = _fit(card, "subject", _subject(card), size, say)
    layers = {
        "background": background,
        "subject": subject,
        "text": _fit(card, "text", _text(card, size), size, say),
        "lineart": _fit(card, "lineart", _lineart(card, subject, say), size, say),
        "back": _fit(card, "back", _back(card, size), size, say),
    }
    if "frame" in card.sources:
        layers["frame"] = _fit(card, "frame", _cutout(card, "frame"), size, say)
    paths = {name: out_dir / f"{name}.png" for name in layers}
    for name, image in layers.items():
        image.save(paths[name])
    return paths


def describe(card, layer) -> str:
    """Where a published layer comes from, in one short phrase."""
    src = card.sources[layer]
    if src.derive:
        return "edges of the subject"
    if src.file is None:
        return {"text": "typography", "back": "back print"}.get(layer, "generated")
    inside = src.file.is_relative_to(card.dir)
    return (src.file.relative_to(card.dir) if inside else src.file).as_posix()


def edges_from_subject(subject):
    """Ink contours on white, derived from a cut-out: the silhouette's outline plus the edges inside it."""
    width, height = subject.size
    alpha = subject.getchannel("A")
    ring = ImageChops.subtract(alpha.filter(ImageFilter.MaxFilter(9)), alpha.filter(ImageFilter.MinFilter(9)))
    flat = Image.new("RGB", (width, height), (255, 255, 255))
    flat.paste(subject.convert("RGB"), (0, 0), alpha)
    edges = flat.convert("L").filter(ImageFilter.FIND_EDGES)
    edges = Image.composite(edges, Image.new("L", (width, height), 0), alpha.point(lambda v: 255 if v > 0 else 0))
    edges = edges.filter(ImageFilter.GaussianBlur(1.1)).point(lambda v: min(255, v * 3))
    return ImageOps.invert(ImageChops.lighter(ring, edges)).convert("RGB")


def _luminance_alpha(v):
    return 0 if v <= 12 else 255 if v >= 140 else (v - 12) * 2


def _has_alpha(im):
    return "A" in im.getbands() or (im.mode == "P" and "transparency" in im.info)


def _border_mean(im):
    """Mean luminance of the outermost pixels — tells a dark canvas from a light one."""
    small = im.convert("L").resize((32, 48), Image.Resampling.BILINEAR)
    px = small.load()
    ring = [px[x, y] for x in range(32) for y in range(48) if x in (0, 31) or y in (0, 47)]
    return sum(ring) / len(ring)


def _fit(card, layer, im, size, say):
    if im.size != size:
        say(f"  {layer} is {im.size[0]}×{im.size[1]} and the background {size[0]}×{size[1]} — rescaled")
        im = im.resize(size, Image.Resampling.LANCZOS)
    return im


def _missing(card, layer, hint):
    return LayerError(f"assets/{card.id}: no {layer} — {hint}")


def _background(card):
    src = card.sources["background"]
    if src.file is None:
        raise _missing(card, "background", "put background.png in source/ or name the file in card.json")
    im = read(src.file)
    return im if im.mode in ("RGB", "RGBA") else im.convert("RGB")


def _subject(card):
    return _cutout(card, "subject")


def _cutout(card, layer):
    src = card.sources[layer]
    if src.file is None:
        raise _missing(card, layer, f"put {layer}.png in source/ or name the file in card.json")
    im = read(src.file)
    if not _has_alpha(im):
        raise LayerError(
            f"assets/{card.id}: {describe(card, layer)} has no alpha channel. The {layer} must be a cut-out "
            "with a transparent background; a painted checkerboard is not transparency."
        )
    return im.convert("RGBA")


def _text(card, size):
    src = card.sources["text"]
    if src.file is None:
        return typography.front(card, size)
    im = read(src.file)
    how = src.convert
    if how == "auto":
        how = _guess_text(im, card)
    if how == "alpha":
        if not _has_alpha(im):
            raise LayerError(
                f"assets/{card.id}: {describe(card, 'text')} has no alpha channel — set convert to luminanceAlpha "
                "(text on black) or inverseLuminance (dark text on white)"
            )
        return im.convert("RGBA")
    if how == "luminanceAlpha":  # luminous text on black: brightness becomes opacity, colours are kept
        alpha = im.convert("L").point(_luminance_alpha)
        return Image.merge("RGBA", (*im.convert("RGB").split(), alpha))
    # inverseLuminance: dark marks on white
    alpha = ImageOps.invert(im.convert("L"))
    rgb = Image.new("RGB", im.size, tuple(int(src.color[i:i + 2], 16) for i in (1, 3, 5))) if src.color else im.convert("RGB")
    return Image.merge("RGBA", (*rgb.split(), alpha))


def _guess_text(im, card):
    if _has_alpha(im):
        return "alpha"
    border = _border_mean(im)
    if border < 60:
        return "luminanceAlpha"
    if border > 200:
        return "inverseLuminance"
    raise LayerError(
        f"assets/{card.id}: cannot tell how to read {describe(card, 'text')} — set convert to alpha, "
        "luminanceAlpha (text on black) or inverseLuminance (dark text on white)"
    )


def _lineart(card, subject, say):
    src = card.sources["lineart"]
    if src.file is None and not src.derive:
        say("  no line art in the asset set — derived from the subject's edges")
    if src.file is None:
        return edges_from_subject(subject)
    im = read(src.file)
    if _has_alpha(im):
        rgba = im.convert("RGBA")
        im = Image.new("RGB", im.size, (255, 255, 255))
        im.paste(rgba, (0, 0), rgba)
    elif _border_mean(im) < 100:
        im = ImageOps.invert(im.convert("RGB"))  # light lines on a dark canvas
    return im.convert("RGB")


def _back(card, size):
    src = card.sources["back"]
    if src.file is None:
        return typography.back_print(card, size)
    return read(src.file).convert("RGBA")
