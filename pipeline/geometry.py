"""Card geometry, defined once in *card space* and consumed by both the GLB writer and the Blender scene.

Card space: x to the right, y up, z towards the viewer; the origin is the centre of the front face; units are
whatever the art says (the default card is 6.3 × 9.45, i.e. 2:3). glTF uses the same axes and units, so the
front face lies at z = 0 and the back at z = -thickness.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

DEFAULTS = {"width": 6.3, "height": 9.45, "thickness": 0.045, "radius": 0.20}
SEGMENTS = 12  # arc segments per corner
FRAME_BAND, FRAME_Z = 0.060, 0.025  # holographic rim: band width, height above the face
GOLD_MARGIN, GOLD_BAND, GOLD_Z = 0.17, 0.018, 0.026  # inner gold line: inset, band width, height
TEXT_Z = 0.014  # text plane — Blender scene only
REFERENCE_Z = -0.025  # hidden background-reference plane — Blender scene only


@dataclass(frozen=True)
class Shape:
    """One mesh: vertices, faces (polygons of any length), the role of every face and a UV per vertex.

    Roles name the surface a face belongs to: ``front``, ``edge``, ``back`` or ``gold``. They are the only thing
    an effect ever binds to, which is what keeps effects independent of the geometry.
    """

    key: str  # stable ASCII name — glTF node name
    label: str  # human name — Blender outliner
    verts: tuple  # (x, y, z) relative to the object origin
    faces: tuple  # tuples of vertex indices, counter-clockwise seen from the visible side
    roles: tuple  # one role per face
    uvs: tuple  # (u, v) per vertex, glTF convention (v = 0 at the top of the image)
    offset: float = 0.0  # height of the object origin in card space
    web: bool = True  # False → helper plane for the Blender scene, never exported


def perimeter(width, height, radius, segments=SEGMENTS):
    """Rounded-rectangle outline: ``4 * (segments + 1)`` points, counter-clockwise, starting at the top-right."""
    radius = max(0.0, min(radius, width / 2, height / 2))
    points = []
    for cx, cy, start in (
        (width / 2 - radius, height / 2 - radius, 0),
        (-(width / 2 - radius), height / 2 - radius, 90),
        (-(width / 2 - radius), -(height / 2 - radius), 180),
        (width / 2 - radius, -(height / 2 - radius), 270),
    ):
        for step in range(segments + 1):
            angle = math.radians(start + step * 90 / segments)
            points.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return points


def _uv(x, y, width, height):
    return (x / width + .5, .5 - y / height)


def _plane(key, label, width, height, radius, z, role, segments):
    outline = perimeter(width, height, radius, segments)
    return Shape(
        key,
        label,
        tuple((x, y, 0.0) for x, y in outline),
        (tuple(range(len(outline))),),
        (role,),
        tuple(_uv(x, y, width, height) for x, y in outline),
        offset=z,
    )


def _ring(key, label, width, height, band, radius, z, role, segments):
    outer = perimeter(width, height, radius, segments)
    inner = perimeter(width - 2 * band, height - 2 * band, max(radius - band, .01), segments)
    count = len(outer)
    return Shape(
        key,
        label,
        tuple((x, y, 0.0) for x, y in outer + inner),
        tuple((i, (i + 1) % count, count + (i + 1) % count, count + i) for i in range(count)),
        (role,) * count,
        tuple(_uv(x, y, width, height) for x, y in outer + inner),
        offset=z,
    )


def card_body(width, height, thickness, radius, segments=SEGMENTS):
    """The slab: front face, rim and back. Every face is wound so its normal points away from the card."""
    outline = perimeter(width, height, radius, segments)
    count = len(outline)
    verts = tuple((x, y, 0.0) for x, y in outline) + tuple((x, y, -thickness) for x, y in outline)
    faces = [(tuple(range(count)), "front")]
    faces += [((i, count + i, count + (i + 1) % count, (i + 1) % count), "edge") for i in range(count)]
    faces.append((tuple(reversed(range(count, 2 * count))), "back"))
    return Shape(
        "card",
        "主体平面 · 完整视差合成",
        verts,
        tuple(face for face, _ in faces),
        tuple(role for _, role in faces),
        tuple(_uv(x, y, width, height) for x, y in outline) * 2,
    )


def build(params=None, segments=SEGMENTS) -> dict[str, Shape]:
    """All shapes of a card. Web shapes are exported; helper planes only exist in the Blender scene."""
    p = {**DEFAULTS, **(params or {})}
    width, height, thickness, radius = (p[k] for k in ("width", "height", "thickness", "radius"))
    return {
        "card": card_body(width, height, thickness, radius, segments),
        "frame": _ring("frame", "外圈 · 全息压边", width, height, FRAME_BAND, radius, FRAME_Z, "edge", segments),
        "gold": _ring("gold", "内圈 · 古金细边", width - GOLD_MARGIN, height - GOLD_MARGIN, GOLD_BAND, radius, GOLD_Z, "gold", segments),
        # Helper planes: they only exist in the Blender scene and are never exported.
        "text": replace(_plane("text", "文字平面 · Alpha PNG", width, height, radius, TEXT_Z, "text", segments), web=False),
        "reference": replace(_plane("reference", "背景平面 · 已在主体材质合成", width, height, radius, REFERENCE_Z, "back", segments), web=False),
    }
