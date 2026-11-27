"""Build an asset set into a model — the one command of the pipeline.

    python pipeline/build.py                        every asset set in assets/
    python pipeline/build.py assets/mega-diancie     one asset set
    python pipeline/build.py assets/cyber-cat --no-blender

Stages, in order:

    layers     assets/<id>/source  → assets/<id>/build/layers/*.png   the registered layers (scratch)
    check      the layers are verified the way the shaders read them
    model      assets/<id>         → models/<id>/                    ← the model, free of any effect
    index      models/index.json, effects/index.json
    blender    assets/<id>/build/card.blend, renders/hero.png        only when Blender is available

The model is complete after ``model``: ``card.glb`` (geometry, one material per surface role), the layers and
``model.json``. No effect is stored in it — effects are chosen at render time, in the demo.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

if __package__ in (None, ""):  # python pipeline/build.py — make the repository root importable instead
    _here = str(Path(__file__).resolve().parent)
    sys.path[:] = [entry for entry in sys.path if entry != _here]
    sys.path.insert(0, str(Path(_here).parent))

from pipeline import REPO
from pipeline import card as card_module
from pipeline import manifest, model, prepare, validate
from pipeline.blender.ensure import ensure_blender

SCENES = Path(__file__).resolve().parent / "blender"


class BuildError(RuntimeError):
    """A stage failed. Whatever was published before it stays valid."""


def _rel(path) -> str:
    """A path as the log should show it: relative to the working directory, always with forward slashes."""
    path = Path(path).resolve()
    try:
        return path.relative_to(Path.cwd()).as_posix()
    except ValueError:
        return path.as_posix()


def _count(noun, count) -> str:
    return f"{count} {noun}" + ("" if count == 1 else "s")


def _fresh(path, since) -> bool:
    return path.is_file() and path.stat().st_mtime >= since - 1


def _origin(card, layer) -> str:
    src = card.sources[layer]
    origin = prepare.describe(card, layer)
    if src.file is not None and layer == "text" and src.convert != "auto":
        origin += f" → {src.convert}"
    return origin


def blender_stage(card, model_dir, blender, render=True, runner=None, log=None):
    """Run Blender on ``pipeline/blender/build_scene.py``. Raises ``BuildError`` when an output is missing.

    ``runner(command, env)`` defaults to ``subprocess.run``; tests inject one that only pretends to run Blender.
    """
    say = log or (lambda tag, message: None)
    build_dir = card.build_dir
    config = REPO / "tools" / "blender-config"  # the pipeline's own preferences, never the user's
    config.mkdir(parents=True, exist_ok=True)
    command = [
        str(blender), "--background", "--factory-startup", "--python-exit-code", "1",
        "--python", str(SCENES / "build_scene.py"), "--", str(card.dir), str(model_dir), str(build_dir),
    ]
    if not render:
        command.append("--skip-render")
    started = time.time()
    code = (runner or subprocess.run)(command, env={**os.environ, "BLENDER_USER_CONFIG": str(config)}).returncode
    if code != 0:
        raise BuildError(
            f"Blender exited with code {code}. models/{card.id} is complete, but assets/{card.id}/build/card.blend "
            "was not rebuilt"
        )
    expected = ["card.blend", "verification.json", *(["renders/hero.png"] if render else [])]
    missing = [name for name in expected if not _fresh(build_dir / name, started)]
    if missing:
        raise BuildError("Blender finished without writing " + ", ".join(f"assets/{card.id}/build/{n}" for n in missing))
    return started


def build(card_dir, models_dir=None, effects_dir=None, blender="auto", download=False, render=True, runner=None, log=None) -> Path:
    """Build one asset set; returns ``models/<id>``.

    ``blender`` is ``"auto"`` (look for an installation), a path to an executable, or ``None`` (skip the stage).
    """
    say = log or (lambda tag, message: print(f"[{tag}]".ljust(12) + message, flush=True))
    card = card_module.load(card_dir)
    models_dir = Path(models_dir) if models_dir else REPO / "models"
    effects_dir = Path(effects_dir) if effects_dir else REPO / "effects"
    build_dir = card.build_dir
    layers_dir = build_dir / "layers"
    say("card", f"{card.id} — {card.title}")

    notes = []
    if layers_dir.exists():
        shutil.rmtree(layers_dir)
    prepare.prepare(card, layers_dir, log=notes.append)
    for layer in card.sources:
        say("layers", f"{layer:<11}{_origin(card, layer)}")
    for note in notes:
        say("layers", note.strip())

    report = validate.validate(layers_dir, build_dir / "asset-validation.json")
    width, height = report["background"]["size"]
    say("check", f"{_count('layer', len(report))} registered at {width}×{height}")

    model_dir = model.publish(card, layers_dir, models_dir)
    glb_size = (model_dir / "card.glb").stat().st_size / 1024
    say("model", f"{_rel(model_dir)} — card.glb {glb_size:.1f} KB, {len(report)} layers, model.json")

    index_notes = []
    models, effects = manifest.refresh(models_dir, effects_dir, warn=index_notes.append)
    say("index", f"models/index.json ({_count('model', len(models['models']))}) · "
                 f"effects/index.json ({_count('effect', len(effects['effects']))})")
    for note in index_notes:
        say("index", note)

    if blender is None:
        say("blender", "skipped (--no-blender) — card.blend and the hero render were not rebuilt")
    else:
        exe = ensure_blender(REPO, override=None if blender == "auto" else blender, download=download,
                             log=lambda note: say("blender", note))
        if exe is None:
            say("blender", "not found — card.blend and the hero render were not rebuilt; the model itself is complete")
            say("blender", "install Blender 4.5 LTS, or re-run with --download-blender")
        else:
            started = blender_stage(card, model_dir, exe, render=render, runner=runner, log=say)
            blend = (build_dir / "card.blend").stat().st_size / 1048576
            outputs = f"card.blend {blend:.1f} MB · verification.json" + (", renders/hero.png" if render else "")
            say("blender", f"{_rel(build_dir)} — {outputs} · {time.time() - started:.0f} s")

    say("done", f"{_rel(model_dir)} is ready — pick it in the demo")
    return model_dir


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(prog="python pipeline/build.py", description="Build asset sets into models.")
    parser.add_argument("assets", nargs="*", help="asset set folders (default: every assets/*/ that has a card.json)")
    parser.add_argument("--models-dir", help="where models are written (default: models/)")
    parser.add_argument("--effects-dir", help="where effect packs are indexed (default: effects/)")
    stage = parser.add_mutually_exclusive_group()
    stage.add_argument("--no-blender", action="store_true", help="skip the Blender project and the hero render")
    stage.add_argument("--blender", metavar="EXE", help="use this Blender executable")
    parser.add_argument("--download-blender", action="store_true",
                        help="install the official portable Blender 4.5 into tools/ when none is found")
    parser.add_argument("--skip-render", action="store_true", help="write card.blend without rendering hero.png")
    args = parser.parse_args(argv)
    folders = [Path(name) for name in args.assets] or sorted(file.parent for file in (REPO / "assets").glob("*/card.json"))
    if not folders:
        parser.error("no asset sets found — assets/<id>/card.json")
    options = {
        "models_dir": args.models_dir, "effects_dir": args.effects_dir, "download": args.download_blender,
        "render": not args.skip_render, "blender": None if args.no_blender else (args.blender or "auto"),
    }
    for folder in folders:
        try:
            build(folder, **options)
        except (ValueError, RuntimeError, OSError) as error:
            print(f"{'[error]'.ljust(12)}{error}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
