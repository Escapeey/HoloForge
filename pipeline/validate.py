"""Check the prepared layers the way the shaders read them. Anything that would look wrong raises."""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from .card import LAYERS, OPTIONAL

MIN_SIZE = 256  # px on the short side
ALPHA = ("subject", "text", "frame")  # layers that must be cut-outs with truly transparent pixels


def validate(layers_dir, report=None) -> dict:
    """Raise ``ValueError`` on a layer the shaders could not use; return (and optionally write) the report."""
    folder = Path(layers_dir)
    result, size = {}, None
    for name in LAYERS:
        file = folder / f"{name}.png"
        if name in OPTIONAL and not file.is_file():
            continue
        with Image.open(file) as im:
            if im.format != "PNG":
                raise ValueError(f"{file} is not a PNG")
            if size is None:
                size = im.size
            if im.size != size:
                raise ValueError(f"Layer dimensions differ: {name} is {im.size[0]}×{im.size[1]}, subject is {size[0]}×{size[1]}")
            if min(im.size) < MIN_SIZE:
                raise ValueError(f"Artwork is too small: {name} is {im.size[0]}×{im.size[1]}, needs at least {MIN_SIZE}px")
            item = {"size": list(im.size), "mode": im.mode}
            # A cut-out must be a real one; a back with an alpha channel (the generated ink mask, or back art with
            # transparent parts) is held to the same standard.
            if name in ALPHA or (name == "back" and "A" in im.getbands()):
                if "A" not in im.getbands():
                    raise ValueError(f"{name} lacks real alpha; a painted checkerboard is invalid")
                hist = im.getchannel("A").histogram()
                total = sum(hist)
                transparent, solid = sum(hist[:16]) / total, sum(hist[128:]) / total
                if transparent < .01 or solid < .001:
                    raise ValueError(f"{name} needs both visible and truly transparent pixels")
                item.update(transparent_fraction=round(transparent, 4), visible_fraction=round(solid, 4))
            if name == "lineart":
                lo, hi = im.convert("L").getextrema()
                if lo > 80 or hi < 230:
                    raise ValueError("Line art needs dark contours on white")
                item.update(darkest=lo, lightest=hi)
            result[name] = item
    if report:
        Path(report).parent.mkdir(parents=True, exist_ok=True)
        Path(report).write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    return result
