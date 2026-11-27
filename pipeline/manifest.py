"""``models/index.json`` and ``effects/index.json`` — the two lists the demo offers.

Both files are committed *and* produced live by the demo server, so a freshly built model or a new effect pack
shows up without anyone having to rebuild an index by hand.
"""
from __future__ import annotations

import json
from pathlib import Path

SCHEMA = 1
#: What each list says about one entry. Everything else stays in the pack's own file and is loaded on demand.
MODEL_FIELDS = ("id", "title", "subtitle", "edition", "collection", "order")
EFFECT_FIELDS = ("id", "name", "nameEn", "description", "order")


def _entry(file: Path, fields: tuple, folder: str, warn) -> dict | None:
    """One index entry, or ``None`` when the file cannot be listed — which is then reported through ``warn``.

    An entry is only left out for what would break the demo (unreadable file, unknown schema, an ``id`` that is
    not the folder the demo fetches the pack from). What an effect *contains* is validated where it is compiled:
    ``demo/src/effects/compile.js``.
    """
    try:
        doc = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        warn(f"{file.as_posix()} is not a readable JSON file — left out of the index ({error})")
        return None
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
        found = doc.get("schema") if isinstance(doc, dict) else type(doc).__name__
        warn(f"{file.as_posix()}: schema {found!r} — left out of the index (this version reads schema {SCHEMA})")
        return None
    if doc.get("id", folder) != folder:
        warn(f"{file.as_posix()}: id {doc['id']!r} is not its folder name {folder!r} — left out of the index")
        return None
    order = doc.get("order")
    return {
        "id": folder,
        **{name: doc.get(name, "") for name in fields if name not in ("id", "order")},
        "order": order if isinstance(order, (int, float)) and not isinstance(order, bool) else 0,
    }


def models_index(models_dir, warn=None) -> dict:
    warn = warn or (lambda message: None)
    folder = Path(models_dir)
    entries = (_entry(file, MODEL_FIELDS, file.parent.name, warn) for file in sorted(folder.glob("*/model.json")))
    models = [entry for entry in entries if entry]
    models.sort(key=lambda item: (item["order"], item["id"]))
    return {"schema": SCHEMA, "models": models}


def effects_index(effects_dir, warn=None) -> dict:
    warn = warn or (lambda message: None)
    folder = Path(effects_dir)
    entries = (_entry(file, EFFECT_FIELDS, file.parent.name, warn) for file in sorted(folder.glob("*/effect.json")))
    effects = [entry for entry in entries if entry]
    effects.sort(key=lambda item: (item["order"], item["id"]))
    return {"schema": SCHEMA, "effects": effects}


def refresh(models_dir, effects_dir, warn=None) -> tuple[dict, dict]:
    """Rewrite both index files; returns them."""
    models, effects = models_index(models_dir, warn), effects_index(effects_dir, warn)
    for folder, index in ((Path(models_dir), models), (Path(effects_dir), effects)):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return models, effects
