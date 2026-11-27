"""``card.json`` — the manifest of one asset set.

It describes WHAT a card is — art files, identity text, parallax — and never how it shines. Every field except
``title`` is optional: layers that are not named are found by file name, and layers that are missing are
generated during the build.

    assets/cyber-cat/
    ├── card.json
    └── source/          subject, background, lineart, frame (text and back are optional too)

``frame`` is the one layer that is never generated: a border printed on the card, fixed to it (no parallax),
above the subject and below the text. An asset set without one simply has none.
"""
from __future__ import annotations

import json
import re
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path

from . import geometry

SCHEMA = 1
#: Every layer a model is made of, in the order they are published. ``frame`` is optional; of the rest, whatever
#: the asset set does not ship is generated during the build.
LAYERS = ("subject", "background", "text", "lineart", "back", "frame")
OPTIONAL = ("frame",)
#: Layers that must be cut-outs with real alpha.
CUTOUTS = ("subject", "frame")
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp")
CONVERSIONS = ("auto", "alpha", "luminanceAlpha", "inverseLuminance")
#: File-name stems (case-insensitive) recognised for each layer when ``source`` does not name a file.
ALIASES = {
    "subject": ("subject", "主体", "角色", "foreground", "character"),
    "background": ("background", "背景", "bg", "backdrop"),
    "text": ("text", "文字", "字体", "typography"),
    "lineart": ("lineart", "线描图", "线稿", "line", "ink"),
    "back": ("back", "背面", "cardback"),
    "frame": ("frame", "border", "边框", "边条", "overlay"),
}
DEFAULTS = {
    "edition": "001 / 001",
    "parallax": {"subjectScale": 1.25, "subjectDepth": 0.4, "backgroundDepth": -0.25},
    "safeArea": {"scale": 1.12, "offset": [-0.06, -0.085]},
    "geometry": dict(geometry.DEFAULTS),
}
TEXT_FIELDS = ("title", "subtitle", "technique", "tagline", "edition", "collection", "description")
FIELDS = {"schema", "id", "font", "order", "source", *TEXT_FIELDS, *DEFAULTS}
SOURCE_FIELDS = {"file", "convert", "color", "from", "mode"}
ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


class CardError(ValueError):
    """The asset set cannot be used as written."""


@dataclass
class Source:
    """Where one published layer comes from."""

    layer: str
    file: Path | None = None  # None → the pipeline generates the layer
    convert: str = "auto"  # how the pixels are read, one of CONVERSIONS
    color: str | None = None  # fill colour for `inverseLuminance`, `#rrggbb`
    derive: str | None = None  # 'edges' → derived from another layer
    found_by_name: bool = False  # the file was not named in card.json, only detected

    @property
    def generated(self) -> bool:
        return self.file is None and self.derive is None


@dataclass
class Card:
    id: str
    dir: Path
    title: str
    source_dir: Path
    subtitle: str = ""
    technique: str = ""
    tagline: str = ""
    edition: str = DEFAULTS["edition"]
    collection: str = ""
    description: str = ""
    font: str | None = None
    order: int = 0
    sources: dict[str, Source] = field(default_factory=dict)
    parallax: dict = field(default_factory=lambda: deepcopy(DEFAULTS["parallax"]))
    safe_area: dict = field(default_factory=lambda: deepcopy(DEFAULTS["safeArea"]))
    geometry: dict = field(default_factory=lambda: deepcopy(DEFAULTS["geometry"]))

    @property
    def build_dir(self) -> Path:
        """Scratch space for one build: layers, the Blender project, renders. Not published."""
        return self.dir / "build"

    @property
    def text(self) -> dict:
        """Identity text as the typography functions expect it."""
        return {key: getattr(self, key) for key in TEXT_FIELDS if key != "description"}


def load(card_dir, log=None) -> Card:
    """Read and validate ``<card_dir>/card.json`` and resolve where every layer comes from."""
    card_dir = Path(card_dir).resolve()
    file = card_dir / "card.json"
    if not file.is_file():
        raise CardError(f"No card.json in {card_dir} — an asset set needs one (see docs/card-json.md)")
    try:
        data = json.loads(file.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as error:
        raise CardError(f"{file}: not valid JSON — {error}") from None
    if not isinstance(data, dict):
        raise CardError(f"{file}: expected a JSON object")
    for key in sorted(set(data) - FIELDS):
        raise CardError(f"{file}: unknown field '{key}' — valid fields: {', '.join(sorted(FIELDS))}")

    card_id = str(data.get("id") or card_dir.name)
    if not ID.match(card_id):
        raise CardError(f"{file}: id '{card_id}' must be lower-case letters, digits and dashes (it is a URL path)")
    title = str(data.get("title") or "").strip()
    if not title:
        raise CardError(f"{file}: 'title' is required")
    source = data.get("source", {})
    if not isinstance(source, dict):
        raise CardError(f"{file}: 'source' must be an object")

    card = Card(
        id=card_id,
        dir=card_dir,
        title=title,
        source_dir=card_dir / "source",
        subtitle=_text(data, "subtitle", file),
        technique=_text(data, "technique", file),
        tagline=_text(data, "tagline", file),
        edition=_text(data, "edition", file) or DEFAULTS["edition"],
        collection=_text(data, "collection", file),
        description=_text(data, "description", file),
        order=_integer(data.get("order", 0), "order", file),
    )
    for name in ("parallax", "safeArea", "geometry"):
        setattr(card, {"safeArea": "safe_area"}.get(name, name), _section(data, name, file))
    font = data.get("font")
    if font is not None:
        font = str(font)
        if not Path(font).is_absolute() and (card_dir / font).is_file():
            font = str(card_dir / font)
        card.font = font
    for layer in LAYERS:
        if layer not in source:
            found = detect(card_dir, layer)
            if found is None:
                if layer not in OPTIONAL:
                    card.sources[layer] = Source(layer)
                continue
            spec, found_by_name = {"file": found.name}, True
        else:
            spec, found_by_name = source[layer], False
        if layer in OPTIONAL and spec is None:
            continue  # spelled out: this asset set has no such layer
        card.sources[layer] = _source(layer, spec, card_dir, file, found_by_name)
        if log and found_by_name:
            log(f"  {layer}: no entry in card.json — using {found.relative_to(card_dir)}")
    return card


def detect(card_dir, layer) -> Path | None:
    """First image in ``source/`` whose file name matches one of the layer's aliases."""
    folder = Path(card_dir) / "source"
    if not folder.is_dir():
        return None
    names = {alias.lower() for alias in ALIASES.get(layer, ())}
    for file in sorted(folder.iterdir()):
        if file.suffix.lower() in IMAGE_SUFFIXES and file.stem.lower() in names:
            return file
    return None


def _source(layer, spec, card_dir, file, found_by_name) -> Source:
    if spec is None:
        return Source(layer)  # explicitly generated
    if isinstance(spec, str):
        spec = {"file": spec}
    if not isinstance(spec, dict):
        raise CardError(f"{file}: source.{layer} must be a file name or an object")
    for key in sorted(set(spec) - SOURCE_FIELDS):
        raise CardError(f"{file}: source.{layer}: unknown field '{key}'")
    if "from" in spec:
        if layer != "lineart" or spec["from"] != "subject" or spec.get("mode", "edges") != "edges":
            raise CardError(f"{file}: source.{layer}: only lineart supports {{\"from\": \"subject\", \"mode\": \"edges\"}}")
        return Source(layer, derive="edges")
    if "file" not in spec:
        raise CardError(f"{file}: source.{layer} needs 'file' (or set it to null to generate the layer)")
    path = card_dir / "source" / str(spec["file"])
    if not path.is_file():
        raise CardError(f"{file}: source.{layer}: {path} does not exist")
    convert = spec.get("convert", "auto")
    if convert not in CONVERSIONS:
        raise CardError(f"{file}: source.{layer}.convert must be one of {', '.join(CONVERSIONS)}")
    color = spec.get("color")
    if color is not None and not re.match(r"^#[0-9a-fA-F]{6}$", str(color)):
        raise CardError(f"{file}: source.{layer}.color must look like #f4d087")
    return Source(layer, file=path.resolve(), convert=convert, color=color, found_by_name=found_by_name)


def _text(data, key, file) -> str:
    value = data.get(key, "")
    if value is None:
        return ""
    if not isinstance(value, str):
        raise CardError(f"{file}: '{key}' must be a string")
    return value.strip()


def _integer(value, key, file) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise CardError(f"{file}: '{key}' must be an integer")
    return value


def _number(value, where) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value or value in (float("inf"), float("-inf")):
        raise CardError(f"{where}: expected a number, got {value!r}")
    return float(value)


def _section(data, name, file) -> dict:
    value = data.get(name)
    if value is None:
        return deepcopy(DEFAULTS[name])
    if not isinstance(value, dict):
        raise CardError(f"{file}: '{name}' must be an object")
    for key in sorted(set(value) - set(DEFAULTS[name])):
        raise CardError(f"{file}: {name}: unknown field '{key}' — valid: {', '.join(DEFAULTS[name])}")
    result = deepcopy(DEFAULTS[name])
    for key, item in value.items():
        if name == "safeArea" and key == "offset":
            if not isinstance(item, (list, tuple)) or len(item) != 2:
                raise CardError(f"{file}: safeArea.offset must be [x, y]")
            result["offset"] = [_number(v, f"{file}: safeArea.offset") for v in item]
            continue
        result[key] = _number(item, f"{file}: {name}.{key}")
    if name == "geometry":
        width, height, thickness, radius = (result[k] for k in ("width", "height", "thickness", "radius"))
        if min(width, height, thickness) <= 0 or not 0.01 <= radius <= min(width, height) / 2:
            raise CardError(f"{file}: geometry needs width, height, thickness > 0 and 0.01 <= radius <= half the short side")
    return result
