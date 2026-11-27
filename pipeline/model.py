"""Publish a built card as ``models/<id>/`` — the effect-free model the demo loads."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from PIL import Image

from . import geometry, glb
from .card import LAYERS, OPTIONAL

SCHEMA = 1
#: The layer files of a model, in the order ``card.LAYERS`` gives. Layers are named, not numbered: an effect asks
#: for one by name. The optional ones are published only when the asset set ships them.


def publish(card, layers_dir, models_dir) -> Path:
    """Write ``<models_dir>/<id>`` through a staging directory, so it is never seen half-written."""
    models_dir = Path(models_dir)
    model_dir = models_dir / card.id
    staging = models_dir / f".{card.id}.staging"
    retired = models_dir / f".{card.id}.retired"
    for path in (staging, retired):
        shutil.rmtree(path, ignore_errors=True)
    (staging / "layers").mkdir(parents=True)

    shapes = list(geometry.build(card.geometry).values())
    glb.write(staging / "card.glb", shapes, extras={"card": card.id})
    layers_dir = Path(layers_dir)
    names = [name for name in LAYERS if name not in OPTIONAL or (layers_dir / f"{name}.png").is_file()]
    for name in names:
        shutil.copyfile(layers_dir / f"{name}.png", staging / "layers" / f"{name}.png")
    with Image.open(staging / "layers" / "background.png") as im:
        size = list(im.size)

    roles = list(dict.fromkeys("web_" + role for shape in shapes if shape.web for role in shape.roles))
    doc = {
        "schema": SCHEMA,
        "id": card.id,
        "title": card.title,
        "subtitle": card.subtitle,
        "technique": card.technique,
        "tagline": card.tagline,
        "edition": card.edition,
        "collection": card.collection,
        "description": card.description,
        "order": card.order,
        "geometry": {"file": "card.glb", **card.geometry},
        "roles": roles,
        "layers": {name: f"layers/{name}.png" for name in names},
        # True → ``back`` is the generated ink mask (white glyphs, alpha = ink density) and an effect colours it
        # with its ink colour; False → it is the asset set's own back art and is shown as it is.
        "backPrint": card.sources["back"].generated,
        "size": size,
        "parallax": dict(card.parallax),
        "safeArea": {**card.safe_area, "offset": list(card.safe_area["offset"])},
    }
    (staging / "model.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if model_dir.exists():
        model_dir.replace(retired)
    staging.replace(model_dir)
    shutil.rmtree(retired, ignore_errors=True)
    return model_dir


def read_model(model_dir) -> dict:
    """``model.json`` of a published model."""
    return json.loads((Path(model_dir) / "model.json").read_text(encoding="utf-8"))


def all_models(models_dir) -> list:
    """Every directory under `models_dir` that has a ``model.json``."""
    return sorted(path.parent for path in Path(models_dir).glob("*/model.json"))
