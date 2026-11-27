"""A tiny glTF 2.0 binary (GLB) writer — no Blender, no numpy, deterministic output.

The file it writes is deliberately plain: one node per shape, one primitive per surface *role*, flat normals,
one neutral material per role. Materials are named ``web_<role>`` and carry ``extras.role``; the demo replaces
them at run time, and any other glTF viewer still shows a sensible card.
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

#: Order of the materials in the file, and the neutral (linear) colour shown by viewers without effects.
PREVIEW = {
    "front": (0.8, 0.8, 0.8, 0.0, 0.5),
    "edge": (0.55, 0.34, 0.1, 0.8, 0.35),
    "back": (0.025, 0.042, 0.064, 0.0, 0.6),
    "gold": (0.52, 0.36, 0.15, 1.0, 0.3),
    "text": (1.0, 1.0, 1.0, 0.0, 0.5),
}
FLOAT, USHORT, UINT, UCHAR = 5126, 5123, 5125, 5121
ARRAY, ELEMENT = 34962, 34963  # bufferView targets
GENERATOR = "holoforge"


def _face_normal(verts, face):
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = (verts[i] for i in face[:3])
    u = (bx - ax, by - ay, bz - az)
    v = (cx - ax, cy - ay, cz - az)
    n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    length = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) or 1.0
    return tuple(c / length for c in n)


def encode(shapes, extras=None) -> bytes:
    """Serialise shapes (anything with the fields of ``geometry.Shape``) into a GLB."""
    shapes = [shape for shape in shapes if shape.web]
    roles = [role for role in PREVIEW if any(role in shape.roles for shape in shapes)]
    nodes, meshes, accessors, views, blob = [], [], [], [], bytearray()

    def add(data, component, kind, count, target):
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data), "target": target})
        blob.extend(data)
        accessor = {"bufferView": len(views) - 1, "componentType": component, "count": count, "type": kind}
        accessors.append(accessor)
        return len(accessors) - 1

    for shape in shapes:
        primitives = []
        for role in dict.fromkeys(shape.roles):
            position, normal, uv, indices = [], [], [], []
            for face, face_role in zip(shape.faces, shape.roles):
                if face_role != role:
                    continue
                # Every face owns its vertices, so each normal is exactly the face normal.
                n = _face_normal(shape.verts, face)
                first = len(position) // 3
                for index in face:
                    position.extend(shape.verts[index])
                    normal.extend(n)
                    uv.extend(shape.uvs[index])
                indices += [v for k in range(1, len(face) - 1) for v in (first, first + k, first + k + 1)]
            primitive = {"attributes": {}, "material": roles.index(role), "extras": {"role": role}}
            primitive["attributes"]["POSITION"] = add(struct.pack(f"<{len(position)}f", *position), FLOAT, "VEC3", len(position) // 3, ARRAY)
            primitive["attributes"]["NORMAL"] = add(struct.pack(f"<{len(normal)}f", *normal), FLOAT, "VEC3", len(normal) // 3, ARRAY)
            primitive["attributes"]["TEXCOORD_0"] = add(struct.pack(f"<{len(uv)}f", *uv), FLOAT, "VEC2", len(uv) // 2, ARRAY)
            width = 4 if len(position) // 3 > 65535 else 2
            primitive["indices"] = add(struct.pack(f"<{len(indices)}{'I' if width == 4 else 'H'}", *indices), UINT if width == 4 else USHORT, "SCALAR", len(indices), ELEMENT)
            accessors[primitive["attributes"]["POSITION"]].update(min=[min(position[i::3]) for i in range(3)], max=[max(position[i::3]) for i in range(3)])
            primitives.append(primitive)
        own_roles = list(dict.fromkeys(shape.roles))
        meshes.append({"name": shape.key, "primitives": primitives, "extras": {"roles": own_roles}})
        node = {"name": shape.key, "mesh": len(meshes) - 1, "extras": {"roles": own_roles, "label": shape.label}}
        if shape.offset:
            node["translation"] = [0.0, 0.0, shape.offset]
        nodes.append(node)
    nodes.append({"name": "card-root", "children": list(range(len(nodes)))})
    blob += b"\0" * (-len(blob) % 4)  # the BIN chunk is padded to four bytes; the buffer covers the padding
    doc = {
        "asset": {"version": "2.0", "generator": GENERATOR},
        "extras": {"axes": "x right, y up, z towards the viewer; origin at the centre of the front face", **(extras or {})},
        "scene": 0,
        "scenes": [{"name": "Card", "nodes": [len(nodes) - 1]}],
        "nodes": nodes,
        "materials": [
            {
                "name": f"web_{role}",
                "doubleSided": False,
                "pbrMetallicRoughness": {
                    "baseColorFactor": list(PREVIEW[role][:3]) + [1.0],
                    "metallicFactor": PREVIEW[role][3],
                    "roughnessFactor": PREVIEW[role][4],
                },
                "extras": {"role": role},
            }
            for role in roles
        ],
        "meshes": meshes,
        "accessors": accessors,
        "bufferViews": views,
        "buffers": [{"byteLength": len(blob)}],
    }
    json_chunk = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    json_chunk += b" " * (-len(json_chunk) % 4)
    total = 12 + 8 + len(json_chunk) + 8 + len(blob)
    return b"".join(
        (
            struct.pack("<4sII", b"glTF", 2, total),
            struct.pack("<I4s", len(json_chunk), b"JSON"),
            json_chunk,
            struct.pack("<I4s", len(blob), b"BIN\0"),
            bytes(blob),
        )
    )


def write(path, shapes, extras=None) -> Path:
    path = Path(path)
    data = encode(shapes, extras)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path
