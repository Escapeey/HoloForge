"""Export a hand-edited ``card.blend`` as ``models/<id>/card.glb``. Runs INSIDE Blender.

The pipeline writes ``card.glb`` itself and never needs this script. Use it after editing the Blender project by
hand — extra objects, different geometry — when the demo should show exactly what Blender has:

    blender --background --factory-startup --python-exit-code 1 \
        --python pipeline/blender/export_glb.py -- assets/<id>/build models/<id>

It replaces the pipeline-written ``card.glb``. Rebuilding the card writes it again from ``pipeline.geometry``.
"""
import sys
from pathlib import Path

import bpy

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if len(ARGS) < 2:
    raise SystemExit(__doc__)
BUILD_DIR, MODEL_DIR = (Path(arg).resolve() for arg in ARGS[:2])
blend = BUILD_DIR / "card.blend"
if not blend.is_file():
    raise FileNotFoundError("Missing card.blend: " + str(blend))

bpy.ops.wm.open_mainfile(filepath=str(blend))
pivot = bpy.data.objects["转卡控制 · 播放时间线预览"]
pivot.animation_data_clear()
pivot.rotation_euler = (0, 0, 0)

materials = {}
for role in ["front", "edge", "back", "text", "gold"]:
    m = bpy.data.materials.new("web_" + role)
    m.diffuse_color = (.7, .5, .2, 1)
    m.use_nodes = True
    materials[role] = m
# Surface roles are encoded in the first two characters of the pipeline's material names.
SLOT_ROLE = {"01": "front", "02": "text", "03": "edge", "04": "gold", "05": "back"}

bpy.ops.object.select_all(action="DESELECT")
for ob in list(bpy.data.collections["卡牌 · 可复用成品"].objects):
    if ob.type != "MESH":
        continue
    if "文字平面" in ob.name:
        ob.hide_render = True
        continue
    indices = [pol.material_index for pol in ob.data.polygons]
    roles = []
    for slot in ob.data.materials:
        role = SLOT_ROLE.get(slot.name[:2]) if slot else None
        roles.append(role or ("gold" if "古金" in ob.name else "edge"))
    ob.data.materials.clear()
    for role in roles:
        ob.data.materials.append(materials[role])
    for pol, index in zip(ob.data.polygons, indices):
        pol.material_index = index
    ob.select_set(True)
pivot.select_set(True)
output = MODEL_DIR / "card.glb"
bpy.ops.export_scene.gltf(
    filepath=str(output),
    export_format="GLB",
    use_selection=True,
    export_materials="EXPORT",
    export_animations=False,
    export_cameras=False,
    export_lights=False,
    export_yup=True,
)
print("EXPORTED", output)
