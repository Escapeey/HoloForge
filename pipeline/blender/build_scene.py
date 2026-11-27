"""Build the Blender project of one card. Runs INSIDE Blender — it needs ``bpy``.

    blender --background --factory-startup --python-exit-code 1 --python pipeline/blender/build_scene.py -- \
        assets/<id> models/<id> assets/<id>/build [--skip-render]

``pipeline/build.py`` runs this once the model is published. It writes, into the build directory:

    card.blend          the editable project: art packed, parallax driven by one empty
    verification.json   what the project contains
    renders/hero.png    a straight-on Cycles render (unless ``--skip-render``)

The meshes come from ``pipeline.geometry`` — the same shapes the GLB is written from — so the Blender project and
the web model cannot drift apart. Only ``pipeline.card`` and ``pipeline.geometry`` are importable here: Blender's
own Python has no Pillow.
"""
import json
import math
import os
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # the repository root
from pipeline import card as card_module, geometry  # noqa: E402
from pipeline.blender import compat  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if len(ARGS) < 3:
    raise SystemExit(__doc__)
CARD_DIR, MODEL_DIR, BUILD_DIR = (Path(arg).resolve() for arg in ARGS[:3])
SKIP_RENDER = "--skip-render" in ARGS

CARD = card_module.load(CARD_DIR)
shapes = geometry.build(CARD.geometry)
LAYERS = MODEL_DIR / "layers"
RENDERS = BUILD_DIR / "renders"
RENDERS.mkdir(parents=True, exist_ok=True)
SCALE, DEPTH, BG_DEPTH = (CARD.parallax[key] for key in ("subjectScale", "subjectDepth", "backgroundDepth"))

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
for group in list(bpy.data.node_groups):
    if group.bl_idname == "ShaderNodeTree":
        bpy.data.node_groups.remove(group)

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 32
scene.cycles.use_denoising = True
compat.configure_cycles_device(scene)
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 1080, 1500, 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.film_transparent = False
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.render.fps = 24
scene.frame_start, scene.frame_end = 1, 96
world = bpy.data.worlds.new("深靛摄影棚")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (.045, .065, .10, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = .4


def node(tree, typ, name, x=0, y=0):
    n = tree.nodes.new(typ)
    n.name = n.label = name
    n.location = (x, y)
    return n


def link(t, a, ao, b, bi):
    t.links.new(a.outputs[ao], b.inputs[bi])


def val(t, op, name, x, y, a=None, b=None):
    n = node(t, "ShaderNodeMath", name, x, y)
    n.operation = op
    if a is not None:
        n.inputs[0].default_value = a
    if b is not None:
        n.inputs[1].default_value = b
    return n


def vec(t, op, name, x, y):
    n = node(t, "ShaderNodeVectorMath", name, x, y)
    n.operation = op
    return n


def socket(g, name, direction, kind, default=None):
    s = g.interface.new_socket(name=name, in_out=direction, socket_type=kind)
    if default is not None:
        s.default_value = default
    return s


# Reusable view-dependent UV offset. Surface normal controls grazing-angle denominator.
g = bpy.data.node_groups.new("视差 · 通用 UV / Parallax", "ShaderNodeTree")
socket(g, "缩放", "INPUT", "NodeSocketFloat", SCALE)
socket(g, "深度", "INPUT", "NodeSocketFloat", DEPTH)
socket(g, "视差效果", "OUTPUT", "NodeSocketVector")
ni = node(g, "NodeGroupInput", "只调缩放与深度", -1000, 320)
no = node(g, "NodeGroupOutput", "视差效果", 920, 200)
uv = node(g, "ShaderNodeTexCoord", "纹理坐标 UV", -1000, 100)
sub = vec(g, "SUBTRACT", "中心归零 UV − 0.5", -800, 100)
sub.inputs[1].default_value = (.5, .5, .5)
link(g, uv, "UV", sub, 0)
fma = vec(g, "MULTIPLY_ADD", "缩放后加回中心", -570, 100)
fma.inputs[2].default_value = (.5, .5, .5)
link(g, sub, 0, fma, 0)
link(g, ni, "缩放", fma, 1)
geo = node(g, "ShaderNodeNewGeometry", "几何数据 · 视线及法向", -1000, -210)
normal = node(g, "ShaderNodeVectorTransform", "法向 世界 → 物体", -800, -220)
normal.vector_type = "NORMAL"
normal.convert_from = "WORLD"
normal.convert_to = "OBJECT"
link(g, geo, "Normal", normal, "Vector")
view = node(g, "ShaderNodeVectorTransform", "视线 世界 → 物体", -800, -450)
view.vector_type = "VECTOR"
view.convert_from = "WORLD"
view.convert_to = "OBJECT"
link(g, geo, "Incoming", view, "Vector")
dot = vec(g, "DOT_PRODUCT", "视线与法向夹角", -550, -270)
link(g, normal, 0, dot, 0)
link(g, view, 0, dot, 1)
ab = val(g, "ABSOLUTE", "正向角度", -330, -270)
link(g, dot, "Value", ab, 0)
cl = val(g, "MAXIMUM", "限制掠射角防止 UV 爆开", -130, -270, b=.35)
link(g, ab, 0, cl, 0)
dep = val(g, "MULTIPLY", "深度 × 位移单位 0.14", -330, -530, b=.14)
link(g, ni, "深度", dep, 0)
div = val(g, "DIVIDE", "深度 / 夹角", 80, -300)
link(g, dep, 0, div, 0)
link(g, cl, 0, div, 1)
xy = vec(g, "MULTIPLY", "仅保留平面 XY", -320, -730)
xy.inputs[1].default_value = (1, 1, 0)
link(g, view, 0, xy, 0)
sc = vec(g, "SCALE", "矢量缩放 · 深度", 310, -160)
link(g, xy, 0, sc, 0)
link(g, div, 0, sc, "Scale")
add = vec(g, "ADD", "居中 UV + 视线偏移", 650, 200)
link(g, fma, 0, add, 0)
link(g, sc, 0, add, 1)
link(g, add, 0, no, "视差效果")
g["说明"] = "缩放控制 UV。深度正负控制前后反向视差；物体 X 旋转须保留 90°。法向变换用于视线夹角，额外视线变换用于真实平面偏移。"
# Angle-dependent foil shared by face and edges.
f = bpy.data.node_groups.new("镭射 · 条带与木版花纹", "ShaderNodeTree")
socket(f, "UV", "INPUT", "NodeSocketVector")
socket(f, "全息颜色", "OUTPUT", "NodeSocketColor")
socket(f, "条纹遮罩", "OUTPUT", "NodeSocketFloat")
fi = node(f, "NodeGroupInput", "纹理输入", -1100, 250)
fo = node(f, "NodeGroupOutput", "镭射输出", 950, 180)
fg = node(f, "ShaderNodeNewGeometry", "几何视线", -1100, -130)
vt = node(f, "ShaderNodeVectorTransform", "视线到卡牌局部", -900, -130)
vt.vector_type = "VECTOR"
vt.convert_from = "WORLD"
vt.convert_to = "OBJECT"
link(f, fg, "Incoming", vt, 0)
vs = vec(f, "SCALE", "转卡驱动镭射位移", -710, -130)
vs.inputs["Scale"].default_value = 2.4
link(f, vt, 0, vs, 0)
ad = vec(f, "ADD", "UV + 角度", -520, 270)
link(f, fi, "UV", ad, 0)
link(f, vs, 0, ad, 1)
mp = node(f, "ShaderNodeMapping", "映射 · Y 32°", -330, 350)
mp.inputs["Rotation"].default_value[1] = math.radians(32)
link(f, ad, 0, mp, 0)
wave = node(f, "ShaderNodeTexWave", "条带 · 0.55 / 畸变 7", -80, 400)
wave.wave_type = "BANDS"
wave.bands_direction = "X"
wave.inputs["Scale"].default_value = .55
wave.inputs["Distortion"].default_value = 7
wave.inputs["Detail Scale"].default_value = 1.5
link(f, mp, 0, wave, 0)
mp2 = node(f, "ShaderNodeMapping", "映射副本 · 花纹 UV", -700, -420)
link(f, fi, "UV", mp2, 0)
pat = node(f, "ShaderNodeTexNoise", "木版颗粒花纹", -460, -420)
pat.inputs["Scale"].default_value = 94
pat.inputs["Detail"].default_value = 2
link(f, mp2, 0, pat, 0)
mul = node(f, "ShaderNodeMixRGB", "正片叠底", 150, 250)
mul.blend_type = "MULTIPLY"
mul.inputs[0].default_value = .55
link(f, wave, "Color", mul, 1)
plus = node(f, "ShaderNodeMixRGB", "相加 · 花纹", 350, 250)
plus.blend_type = "ADD"
plus.inputs[0].default_value = .12
link(f, mul, 0, plus, 1)
link(f, pat, "Fac", plus, 2)
ramp = node(f, "ShaderNodeValToRGB", "粉 → 黄 → 蓝 → 白", 560, 250)
ramp.color_ramp.elements.remove(ramp.color_ramp.elements[1])
ramp.color_ramp.elements[0].position = .0
ramp.color_ramp.elements[0].color = (.7, .10, .34, 1)
for pos, col in [(.35, (1, .68, .16, 1)), (.68, (.10, .48, 1, 1)), (1, (1, 1, 1, 1))]:
    ramp.color_ramp.elements.new(pos).color = col
link(f, plus, 0, ramp, 0)
link(f, ramp, 0, fo, "全息颜色")
mask = node(f, "ShaderNodeValToRGB", "窄条纹发光遮罩", 370, -80)
mask.color_ramp.elements[0].position = .76
mask.color_ramp.elements[1].position = .94
link(f, wave, "Fac", mask, 0)
link(f, mask, 0, fo, "条纹遮罩")
# The foil is multiplied with the card's own background, which gives every card its pattern of fine grain.
pattern = node(f, "ShaderNodeTexImage", "花纹贴图", -450, -700)
pattern.image = bpy.data.images.load(str(LAYERS / "background.png"), check_existing=True)
link(f, mp2, 0, pattern, "Vector")
link(f, pattern, "Color", mul, 2)

# Loaded images are kept separate and packed for portable blend.
images = {key: bpy.data.images.load(str(LAYERS / f"{key}.png"), check_existing=True) for key in ("subject", "text", "background", "lineart", "back")}
images["lineart"].colorspace_settings.name = "Non-Color"
if (LAYERS / "frame.png").is_file():  # only asset sets that ship a border have one
    images["frame"] = bpy.data.images.load(str(LAYERS / "frame.png"), check_existing=True)


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    return m, m.node_tree


def parallax(t, name, scale, depth, x, y):
    n = node(t, "ShaderNodeGroup", name, x, y)
    n.node_tree = g
    n.inputs["缩放"].default_value = scale
    n.inputs["深度"].default_value = depth
    return n


def tex(t, key, name, p, x, y):
    """An image sampled through ``p`` — a parallax group or the safe-area node that follows one (output 0 either way)."""
    n = node(t, "ShaderNodeTexImage", name, x, y)
    n.image = images[key]
    n.extension = "CLIP" if key in ("subject", "text", "lineart") else "EXTEND"
    link(t, p, 0, n, "Vector")
    return n


def bsdf(t, name, x, y):
    b = node(t, "ShaderNodeBsdfPrincipled", name, x, y)
    b.inputs["Metallic"].default_value = 1
    b.inputs["Roughness"].default_value = 1
    b.inputs["Emission Color"].default_value = (0, 0, 0, 1)
    return b


def foil(t, p, x, y):
    n = node(t, "ShaderNodeGroup", "镭射条带", x, y)
    n.node_tree = f
    link(t, p, "视差效果", n, "UV")
    return n


main, t = material("01 · 主体 + 背景 / 核心合成")
out = node(t, "ShaderNodeOutputMaterial", "最终表面", 1760, 360)
pS = parallax(t, f"主体 · {SCALE:g} / {DEPTH:g}", SCALE, DEPTH, -1200, 620)
pB = parallax(t, f"背景 · 1 / {BG_DEPTH:g}", 1, BG_DEPTH, -1200, -160)
# Fixed typography safe region, distinct from parallax controls.
safe = vec(t, "MULTIPLY_ADD", "素材排版安全区", -1200, 1350)
safe.inputs[1].default_value = (CARD.safe_area["scale"], CARD.safe_area["scale"], 1)
safe.inputs[2].default_value = (*CARD.safe_area["offset"], 0)
link(t, pS, "视差效果", safe, 0)
sT = tex(t, "subject", "主体角色 PNG · 换卡替换这里", safe, -950, 600)
bT = tex(t, "background", "背景图 · 换卡替换这里", pB, -950, -140)
fs = foil(t, pS, -930, 260)
fb = foil(t, pB, -930, -500)
over = node(t, "ShaderNodeMixRGB", "叠加 · 主体镭射", -550, 570)
over.blend_type = "OVERLAY"
over.inputs[0].default_value = .14
link(t, sT, "Color", over, 1)
link(t, fs, "全息颜色", over, 2)
sB = bsdf(t, "主体原理化 · 金属1 / 糙度1", -260, 550)
link(t, over, 0, sB, "Base Color")
bov = node(t, "ShaderNodeMixRGB", "背景轻镭射", -550, -180)
bov.blend_type = "OVERLAY"
bov.inputs[0].default_value = .18
link(t, bT, "Color", bov, 1)
link(t, fb, "全息颜色", bov, 2)
bB = bsdf(t, "背景原理化 · 金属1 / 糙度1", -260, -140)
link(t, bov, 0, bB, "Base Color")
# Subtle illumination preserves printing under metallic finish without emitting from subject BSDF.
se = node(t, "ShaderNodeEmission", "只让镭射条纹发光", -60, 90)
link(t, fs, "全息颜色", se, "Color")
sm = val(t, "MULTIPLY", "条纹强度", -320, 90, b=.10)
link(t, fs, "条纹遮罩", sm, 0)
link(t, sm, 0, se, "Strength")
sa = node(t, "ShaderNodeAddShader", "主体 + 条纹", 270, 530)
link(t, sB, 0, sa, 0)
link(t, se, 0, sa, 1)
# White-background contour threshold, restricted to a moving foil sweep.
lt = tex(t, "lineart", "白底线描图 · 换卡替换这里", safe, -900, 1080)
lr = node(t, "ShaderNodeValToRGB", "阈值 · 黑底白线", -630, 1080)
lr.color_ramp.elements[0].position = .06
lr.color_ramp.elements[0].color = (1, 1, 1, 1)
lr.color_ramp.elements[1].position = .25
lr.color_ramp.elements[1].color = (0, 0, 0, 1)
link(t, lt, "Color", lr, 0)
lh = node(t, "ShaderNodeHueSaturation", "线描饱和度 0", -400, 1060)
lh.inputs["Saturation"].default_value = 0
link(t, lr, 0, lh, "Color")
le = node(t, "ShaderNodeEmission", "线描自发光 · 40", -160, 1060)
le.inputs["Color"].default_value = (1, 1, 1, 1)
le.inputs["Strength"].default_value = 40
lm = val(t, "MULTIPLY", "线描 × 镭射扫光", -160, 840)
link(t, lh, 0, lm, 0)
link(t, fs, "条纹遮罩", lm, 1)
la = val(t, "MULTIPLY", "限制辉光覆盖 0.006", 60, 840, b=.006)
link(t, lm, 0, la, 0)
ls = node(t, "ShaderNodeMixShader", "线描发光与镭射结果混合", 520, 600)
link(t, la, 0, ls, 0)
link(t, sa, 0, ls, 1)
link(t, le, 0, ls, 2)
# Voronoi edge star flecks, sparse corners multiplied by animated 4D noise.
v = node(t, "ShaderNodeTexVoronoi", "闪星 · 距离到边缘", -550, -680)
v.feature = "DISTANCE_TO_EDGE"
v.inputs["Scale"].default_value = 105
link(t, pB, "视差效果", v, "Vector")
vr = node(t, "ShaderNodeValToRGB", "细闪点阈值", -310, -660)
vr.color_ramp.elements[0].position = .012
vr.color_ramp.elements[0].color = (1, 1, 1, 1)
vr.color_ramp.elements[1].position = .04
vr.color_ramp.elements[1].color = (0, 0, 0, 1)
link(t, v, "Distance", vr, 0)
hs = node(t, "ShaderNodeHueSaturation", "闪星色相饱和度明度", -70, -650)
hs.inputs["Saturation"].default_value = .6
link(t, vr, 0, hs, "Color")
noise = node(t, "ShaderNodeTexNoise", "闪烁 · 四维噪波", -550, -990)
noise.noise_dimensions = "4D"
noise.inputs["Scale"].default_value = 165
noise.inputs["W"].default_value = 0
noise.inputs["W"].keyframe_insert("default_value", frame=1)
noise.inputs["W"].default_value = 2
noise.inputs["W"].keyframe_insert("default_value", frame=96)
link(t, pB, "视差效果", noise, "Vector")
nr = node(t, "ShaderNodeValToRGB", "稀疏星点", -300, -980)
nr.color_ramp.elements[0].position = .70
nr.color_ramp.elements[1].position = .79
link(t, noise, "Fac", nr, 0)
st = val(t, "MULTIPLY", "星点 × 闪烁", 160, -650)
link(t, hs, 0, st, 0)
link(t, nr, 0, st, 1)
stren = val(t, "MULTIPLY", "闪星亮度", 370, -650, b=5)
link(t, st, 0, stren, 0)
be = node(t, "ShaderNodeEmission", "背景闪星自发光", 600, -330)
be.inputs["Color"].default_value = (.70, .88, 1, 1)
link(t, stren, 0, be, "Strength")
ba = node(t, "ShaderNodeAddShader", "背景 + 闪星", 860, -140)
link(t, bB, 0, ba, 0)
link(t, be, 0, ba, 1)
mix = node(t, "ShaderNodeMixShader", "主体 Alpha 叠加背景", 1340, 400)
link(t, sT, "Alpha", mix, 0)
link(t, ba, 0, mix, 1)
link(t, ls, 0, mix, 2)
# A border printed on the card (the optional ``frame`` layer) lies above the subject and below the text plane. It is
# fixed to the card, so it reads the plain UV — no parallax.
last = mix
if "frame" in images:
    fuv = node(t, "ShaderNodeTexCoord", "边框坐标 · 不做视差", 760, 1000)
    ftex = node(t, "ShaderNodeTexImage", "边框 PNG · 换卡替换这里", 980, 1000)
    ftex.image = images["frame"]
    ftex.extension = "CLIP"
    link(t, fuv, "UV", ftex, "Vector")
    frame_bsdf = bsdf(t, "边框印刷原理化", 1200, 900)
    link(t, ftex, "Color", frame_bsdf, "Base Color")
    last = node(t, "ShaderNodeMixShader", "边框 Alpha 叠加", 1540, 520)
    link(t, ftex, "Alpha", last, 0)
    link(t, mix, 0, last, 1)
    link(t, frame_bsdf, 0, last, 2)
link(t, last, 0, out, "Surface")
# Text plane at zero parallax.
textmat, tt = material("02 · 文字透明 / 深度0")
tp = parallax(tt, "文字 · 1 / 0", 1, 0, -650, 250)
tx = tex(tt, "text", "文字 PNG · 换卡替换这里", tp, -420, 250)
tb = bsdf(tt, "文字原理化", -130, 300)
link(tt, tx, "Color", tb, "Base Color")
# A small text-only emission guarantees typography stays readable at oblique angles.
link(tt, tx, "Color", tb, "Emission Color")
tb.inputs["Emission Strength"].default_value = .35
trans = node(tt, "ShaderNodeBsdfTransparent", "透明底", -130, 0)
tm = node(tt, "ShaderNodeMixShader", "文字 Alpha", 220, 220)
link(tt, tx, "Alpha", tm, 0)
link(tt, trans, 0, tm, 1)
link(tt, tb, 0, tm, 2)
to = node(tt, "ShaderNodeOutputMaterial", "文字表面", 460, 220)
link(tt, tm, 0, to, "Surface")
# Edge slot: only holographic chain plus Bright/Contrast; black base.
edge, et = material("03 · 卡边镭射 / 材质槽2")
eu = node(et, "ShaderNodeTexCoord", "卡边坐标", -650, 0)
ef = node(et, "ShaderNodeGroup", "仅保留镭射", -430, 0)
ef.node_tree = f
link(et, eu, "UV", ef, "UV")
eb = node(et, "ShaderNodeBrightContrast", "亮度1", -180, 0)
eb.inputs["Bright"].default_value = 1
link(et, ef, "全息颜色", eb, "Color")
ep = bsdf(et, "卡边黑色金属", 50, 0)
ep.inputs["Base Color"].default_value = (0, 0, 0, 1)
ep.inputs["Roughness"].default_value = .32
link(et, eb, 0, ep, "Emission Color")
ep.inputs["Emission Strength"].default_value = .42
eo = node(et, "ShaderNodeOutputMaterial", "镭射卡边", 390, 0)
link(et, ep, 0, eo, "Surface")
gold, gt = material("04 · 古金压边")
gp = bsdf(gt, "古金金属", 0, 0)
gp.inputs["Base Color"].default_value = (.63, .37, .10, 1)
gp.inputs["Roughness"].default_value = .29
go = node(gt, "ShaderNodeOutputMaterial", "金边", 360, 0)
link(gt, gp, 0, go, 0)
# The back print (wordmark, title, edition) belongs to the model; the effect decides what it is printed on. The model
# stores either an ink mask — white glyphs whose alpha is the ink density, generated by the pipeline — or back art
# supplied by the asset set. Paper and ink colours are the classic effect's; the Blender-side effect slot (reading
# them from an effect.json) is the step after this restructure. The back shares the front's UVs, so it is sampled
# mirrored to read correctly from behind.
BACK_PAPER, BACK_INK = "#f0f0f1", "#0a0a0a"  # display-referred, like every colour in an effect.json
BACK_EMISSION = .8  # the studio lights aim at the front; the back is a luminous print, as in the legacy project
back, bt = material("05 · 背面印刷 / 纸与墨")
bco = node(bt, "ShaderNodeTexCoord", "背面坐标", -920, -320)
buv = vec(bt, "MULTIPLY_ADD", "背面 UV · 水平镜像", -720, -320)
buv.inputs[1].default_value = (-1, 1, 1)
buv.inputs[2].default_value = (1, 0, 0)
link(bt, bco, "UV", buv, 0)
bim = node(bt, "ShaderNodeTexImage", "背面印刷 PNG · 流水线生成", -500, -320)
bim.image = images["back"]
bim.extension = "EXTEND"
link(bt, buv, 0, bim, "Vector")


def display_linear(hex):
    """'#rrggbb' (display-referred) → linear RGB, the space Blender's colour sockets take."""
    values = [int(hex[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in values) + (1,)


def emit(name, color, x, y):
    e = node(bt, "ShaderNodeEmission", name, x, y)
    e.inputs["Color"].default_value = color
    e.inputs["Strength"].default_value = BACK_EMISSION
    return e


bpa = emit("纸面 · 经典白", display_linear(BACK_PAPER), -260, -140)
if CARD.sources["back"].generated:
    bink = emit("油墨 · 经典黑", display_linear(BACK_INK), -260, -380)
else:  # the asset set's own back art: shown as it is; paper only shows through transparent parts
    bink = emit("背面原画", (1, 1, 1, 1), -260, -380)
    link(bt, bim, "Color", bink, "Color")
bmix = node(bt, "ShaderNodeMixShader", "油墨覆盖纸面", 180, -160)
link(bt, bim, "Alpha", bmix, 0)
link(bt, bpa, 0, bmix, 1)
link(bt, bink, 0, bmix, 2)
bo = node(bt, "ShaderNodeOutputMaterial", "背面", 420, 0)
link(bt, bmix, 0, bo, "Surface")
# Collection and parent pivot keep every imported plane's X rotation visibly at 90 degrees.
cardcol = bpy.data.collections.new("卡牌 · 可复用成品")
scene.collection.children.link(cardcol)
refcol = bpy.data.collections.new("素材平面 · 背景参考")
scene.collection.children.link(refcol)
pivot = bpy.data.objects.new("转卡控制 · 播放时间线预览", None)
cardcol.objects.link(pivot)
pivot["主体缩放"], pivot["主体深度"], pivot["背景深度"] = SCALE, DEPTH, BG_DEPTH
pivot["使用说明"] = "材质的三个参数已通过驱动关联到此物体自定义属性。播放 1–96 帧查看闪卡。"


def shape_object(shape, materials, coll):
    """One mesh from a shared shape.

    Card space (x right, y up, z towards the viewer) becomes Blender space the way a hand-built card would:
    the object keeps an unapplied X rotation of 90°, its origin sits at the shape's height, and every vertex
    stays relative to that origin (which is how ``Shape`` stores them). UVs are flipped back to Blender's
    convention (v = 0 at the bottom).
    """
    roles = list(dict.fromkeys(shape.roles))
    me = bpy.data.meshes.new(shape.label + "网格")
    me.from_pydata([tuple(v) for v in shape.verts], [], list(shape.faces))
    me.update()
    ob = bpy.data.objects.new(shape.label, me)
    coll.objects.link(ob)
    ob.parent = pivot
    ob.rotation_euler = (math.pi / 2, 0, 0)
    ob.location = (0, -shape.offset, 0)
    for role in roles:
        me.materials.append(materials[role])
    for pol in me.polygons:
        pol.material_index = roles.index(shape.roles[pol.index])
    layer = me.uv_layers.new(name="UVMap")
    for pol in me.polygons:
        for li in pol.loop_indices:
            u, v = shape.uvs[me.loops[li].vertex_index]
            layer.data[li].uv = (u, 1 - v)
    ob["导入约定"] = "Alt+G 清空位置；物体模式 X=90°，未应用旋转。"
    return ob


bgmat, bgt = material("06 · 独立背景参考")
bpg = parallax(bgt, f"背景复用 · {BG_DEPTH:g}", 1, BG_DEPTH, -500, 100)
btex = tex(bgt, "background", "背景 PNG", bpg, -280, 100)
bbs = bsdf(bgt, "背景原理化", 0, 100)
link(bgt, btex, 0, bbs, "Base Color")
bout = node(bgt, "ShaderNodeOutputMaterial", "表面", 350, 100)
link(bgt, bbs, 0, bout, 0)
# Material names start with a role number: 01 front, 02 text, 03 edge, 04 gold, 05 back, 06 background reference.
BY_ROLE = {"front": main, "edge": edge, "back": back, "gold": gold, "text": textmat, "reference": bgmat}

card = shape_object(shapes["card"], BY_ROLE, cardcol)
textob = shape_object(shapes["text"], BY_ROLE, cardcol)
# The physical background import is hidden because its BSDF is already mixed into the front face.
bgo = shape_object(shapes["reference"], {**BY_ROLE, "back": bgmat}, refcol)
bgo.hide_render = True
bgo.hide_set(True)
for key in ("frame", "gold"):
    shape_object(shapes[key], BY_ROLE, cardcol)

for n, inp, prop in [(pS, "缩放", "主体缩放"), (pS, "深度", "主体深度"), (pB, "深度", "背景深度")]:
    fc = n.inputs[inp].driver_add("default_value")
    dr = fc.driver
    dr.type = "SCRIPTED"
    v = dr.variables.new()
    v.name = "value"
    v.targets[0].id = pivot
    v.targets[0].data_path = '["' + prop + '"]'
    dr.expression = "value"

for frame, ang in [(1, (-3, 0, -14)), (25, (2, 0, 0)), (49, (4, 0, 14)), (73, (-2, 0, 0)), (96, (-3, 0, -14))]:
    pivot.rotation_euler = [math.radians(x) for x in ang]
    pivot.keyframe_insert("rotation_euler", frame=frame)
# Camera and studio lights.


def aim(o, p):
    o.rotation_euler = (Vector(p) - o.location).to_track_quat("-Z", "Y").to_euler()


bpy.ops.object.camera_add(location=(0, -20, 0))
cam = bpy.context.object
cam.name = "成品相机"
aim(cam, (0, 0, 0))
cam.data.type = "ORTHO"
cam.data.ortho_scale = 11.25
scene.camera = cam
for name, loc, energy, size, color in [
    ("柔光主灯", (-3, -8, 4), 2100, 9, (1, .90, .72)),
    ("正面均匀补光", (3, -7, -2), 1650, 8, (.72, .85, 1)),
    ("顶部金光", (0, -4, 7), 800, 5, (1, .70, .32)),
]:
    bpy.ops.object.light_add(type="AREA", location=loc)
    o = bpy.context.object
    o.name = name
    o.data.energy = energy
    o.data.shape = "DISK"
    o.data.size = size
    o.data.color = color
    aim(o, (0, 0, 0))
for ob in bpy.data.objects:
    if ob.type == "LIGHT":
        ob.data.energy *= .48
# Compositor glow.
compat.configure_compositor(scene)
# Portable Chinese interface and ready-to-open camera view. Preferences are only saved into the pipeline's own
# portable config folder (BLENDER_USER_CONFIG), never into the user's real Blender configuration.
try:
    bpy.context.preferences.view.language = "zh_HANS"
except Exception:
    bpy.context.preferences.view.language = "zh_CN"
bpy.context.preferences.view.use_translate_interface = True
bpy.context.preferences.view.use_translate_tooltips = True
bpy.context.preferences.view.use_translate_new_dataname = False
bpy.context.preferences.view.show_splash = False
if os.environ.get("BLENDER_USER_CONFIG"):
    bpy.ops.wm.save_userpref()
scene.frame_set(25)
bpy.ops.object.select_all(action="DESELECT")
card.select_set(True)
bpy.context.view_layer.objects.active = card
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            area.spaces.active.region_3d.view_perspective = "CAMERA"
            area.spaces.active.shading.type = "MATERIAL"
            area.spaces.active.overlay.show_overlays = False
for im in images.values():
    im.pack()
# What the factory start-up file leaves behind (the default cube's mesh and material) is not part of the project.
bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)


def origin(layer):
    src = CARD.sources[layer]
    if src.file is None:
        return "由主体描边生成" if src.derive else "流水线生成"
    return "source/" + src.file.name


LABEL = {"subject": "主体", "background": "背景", "text": "文字", "lineart": "线描", "back": "背面", "frame": "边框"}
scene["制作说明"] = CARD.title + " · " + CARD.technique + "。按空格播放转动。渲染有高质量辉光。"
scene["素材来源"] = f"资产集 assets/{CARD.id}：" + "，".join(f"{LABEL[layer]} {origin(layer)}" for layer in CARD.sources)
scene.render.filepath = str(RENDERS / "hero.png")

bpy.ops.wm.save_as_mainfile(filepath=str(BUILD_DIR / "card.blend"))
report = {
    "card": CARD.id,
    "blender": bpy.app.version_string,
    "language": bpy.context.preferences.view.language,
    "interface_translation": bpy.context.preferences.view.use_translate_interface,
    "config": bpy.utils.user_resource("CONFIG"),
    "render_engine": scene.render.engine,
    "device": scene.cycles.device,
    "images": {k: {"size": list(v.size), "channels": v.channels, "packed": bool(v.packed_file)} for k, v in images.items()},
    "backPrint": CARD.sources["back"].generated,
    "planes": {o.name: {"rotation_degrees": [round(math.degrees(a), 2) for a in o.rotation_euler], "mode": o.mode} for o in [card, textob, bgo]},
    "parameters": {k: pivot[k] for k in ["主体缩放", "主体深度", "背景深度"]},
    "frames": [1, 25, 49, 73, 96],
}
if not SKIP_RENDER:
    started = time.time()
    bpy.ops.render.render(write_still=True)
    report["hero"] = {"file": "renders/hero.png", "seconds": round(time.time() - started, 1)}
(BUILD_DIR / "verification.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
print("BUILD_AND_HERO_RENDER_COMPLETE" if not SKIP_RENDER else "BUILD_COMPLETE")
