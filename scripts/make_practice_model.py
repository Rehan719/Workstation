"""G158 (FU-2733; P9.12 clauses 1 and 3) - THE PRACTICE MODEL: simple shapes this project makes itself, as a binary glTF.

    python scripts/make_practice_model.py           writes apps/workstation-superapp/public/models/practice-bench.glb
    python scripts/make_practice_model.py --check   exit 1 when the file in the tree is not what this makes

Eight boxes (a bench and seven parts on it), each a named node ("part-0" to "part-7") the viewer pins an annotation to.
It copies no real equipment and nobody's model: it is authored here so the viewer, and its VR entry, can be driven
before a licensed or authored model of real equipment is supplied (FU-2217, the Owner's). Its row of docs/MODELS.json is
practice-bench, its row of docs/SOURCES.json practice-bench-model. Deterministic: no clock, no randomness. The file is
self-contained (its one buffer and no image carry no URI). Standard library only; nothing is fetched.
"""
from __future__ import annotations

import json
import pathlib
import struct
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "apps" / "workstation-superapp" / "public" / "models" / "practice-bench.glb"
#  each part: its middle and its size in metres (x across, y up from the floor, z towards the viewer), and its material
PARTS = (
    ((0.0, 0.80, 0.0), (1.80, 0.08, 0.80), 0),
    ((-0.55, 1.04, 0.0), (0.40, 0.40, 0.40), 1),
    ((-0.55, 1.30, 0.0), (0.24, 0.12, 0.24), 2),
    ((0.0, 0.94, 0.0), (0.30, 0.20, 0.30), 1),
    ((0.0, 1.08, 0.0), (0.10, 0.08, 0.10), 2),
    ((0.50, 0.90, 0.10), (0.34, 0.12, 0.24), 1),
    ((0.50, 1.00, 0.10), (0.06, 0.08, 0.06), 2),
    ((0.75, 0.90, -0.20), (0.12, 0.12, 0.12), 2),
)
MATERIALS = ((0.42, 0.45, 0.50), (0.25, 0.42, 0.62), (0.80, 0.52, 0.18))
_FACES = (((1, 0, 0), (0, 1, 0), (0, 0, 1)), ((-1, 0, 0), (0, 0, 1), (0, 1, 0)), ((0, 1, 0), (0, 0, 1), (1, 0, 0)),
          ((0, -1, 0), (1, 0, 0), (0, 0, 1)), ((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((0, 0, -1), (0, 1, 0), (1, 0, 0)))


def _box() -> tuple:
    """A box of side 1: 24 corners with their face's normal, 36 indices, each face wound outward."""
    pos, nor, idx = [], [], []
    for n, u, v in _FACES:
        at = len(pos)
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            pos.append(tuple((n[i] + a * u[i] + b * v[i]) / 2 for i in range(3)))
            nor.append(tuple(float(x) for x in n))
        idx += [at, at + 1, at + 2, at, at + 2, at + 3]
    return pos, nor, idx


def build() -> bytes:
    pos, nor, idx = _box()
    raw = b"".join(struct.pack("<3f", *p) for p in pos + nor) + struct.pack(f"<{len(idx)}H", *idx)
    size = 12 * len(pos)
    doc = {
        "asset": {"version": "2.0", "generator": "scripts/make_practice_model.py",
                  "copyright": "authored by this project: a made-up practice shape, not real equipment"},
        "scene": 0,
        "scenes": [{"name": "practice bench (made up)", "nodes": list(range(len(PARTS)))}],
        "nodes": [{"name": f"part-{i}", "mesh": m, "translation": list(at), "scale": list(by)}
                  for i, (at, by, m) in enumerate(PARTS)],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1}, "indices": 2, "material": m}]}
                   for m in range(len(MATERIALS))],
        "materials": [{"pbrMetallicRoughness": {"baseColorFactor": [*c, 1.0], "metallicFactor": 0.0,
                                                "roughnessFactor": 0.9}} for c in MATERIALS],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(pos), "type": "VEC3",
             "min": [-0.5] * 3, "max": [0.5] * 3},
            {"bufferView": 1, "componentType": 5126, "count": len(nor), "type": "VEC3"},
            {"bufferView": 2, "componentType": 5123, "count": len(idx), "type": "SCALAR"}],
        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": size, "target": 34962},
                        {"buffer": 0, "byteOffset": size, "byteLength": size, "target": 34962},
                        {"buffer": 0, "byteOffset": 2 * size, "byteLength": 2 * len(idx), "target": 34963}],
        "buffers": [{"byteLength": len(raw)}],
    }
    text = json.dumps(doc, separators=(",", ":"), sort_keys=True).encode("ascii")
    text += b" " * (-len(text) % 4)
    raw += b"\0" * (-len(raw) % 4)
    body = struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(raw), 0x004E4942) + raw
    return struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    made = build()
    if argv == ["--check"]:
        same = OUT.is_file() and OUT.read_bytes() == made
        print("the practice model is what this makes" if same else "the practice model differs from what this makes")
        return 0 if same else 1
    if argv:
        print("usage: python scripts/make_practice_model.py [--check]")
        return 2
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(made)
    print(f"{len(made)} bytes written to {OUT.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
