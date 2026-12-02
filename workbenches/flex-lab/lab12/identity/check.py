"""Compare released GLBs and optional fixed-camera LCD exposures."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct

from .surface import DISPLAY, HOSTS, INK, OLD_GLYPHS


def load(path):
    raw = path.read_bytes()
    size = struct.unpack_from("<I", raw, 12)[0]
    return json.loads(raw[20 : 20 + size]), raw[28 + size :]


def inspect(path):
    doc, binary = load(path)
    body = next(n for n in doc["nodes"] if n["name"] == "FLEX_BODY_MESH")
    mesh = doc["meshes"][body["mesh"]]
    parts = [(p, doc["materials"][p["material"]]) for p in mesh["primitives"]]
    (ink,) = [(p, m) for p, m in parts if m["name"] == INK]
    (ui,) = [(p, m) for p, m in parts if m["name"] in {DISPLAY, "UI"}]
    (glass,) = [(p, m) for p, m in parts if m["name"] == "MAT_FLEX_SCREEN_R06"]

    def image_digest(material):
        texture = material["pbrMetallicRoughness"]["baseColorTexture"]["index"]
        image = doc["images"][doc["textures"][texture]["source"]]
        view = doc["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset", 0)
        return sha256(binary[start : start + view["byteLength"]]).hexdigest()

    return {
        "glyphDraws": [
            n["name"] for n in doc["nodes"] if n["name"] in OLD_GLYPHS and "mesh" in n
        ],
        "glyphMeshes": [
            m["name"] for m in doc["meshes"] if m.get("name") in OLD_GLYPHS
        ],
        "displayImage": image_digest(ui[1]),
        "inkAtlas": image_digest(ink[1]),
        "inkPrimitive": ink[0],
        "uiAttributes": ui[0]["attributes"],
        "glass": glass,
        "ui": ui[1],
    }


def compare(before, after):
    result = {}
    for aid in sorted(HOSTS):
        a = inspect(before / (aid + ".glb"))
        b = inspect(after / (aid + ".glb"))
        assert sorted(a["glyphDraws"]) == (sorted(OLD_GLYPHS) if aid == "room" else [])
        assert not b["glyphMeshes"] and not b["glyphDraws"]
        for key in (
            "displayImage",
            "inkAtlas",
            "uiAttributes",
            "inkPrimitive",
            "glass",
        ):
            assert a[key] == b[key], (aid, key)
        mat = b["ui"]
        assert (
            mat["name"] == DISPLAY
            and mat["emissiveTexture"]
            == mat["pbrMetallicRoughness"]["baseColorTexture"]
        )
        result[aid] = {
            "removedOldDraws": a["glyphDraws"],
            "remainingOldDraws": b["glyphDraws"],
            "originalUIsha256": b["displayImage"],
            "R10inkAtlasSha256": b["inkAtlas"],
            "glassAndUIUVsPreserved": True,
            "emissiveFactor": mat["emissiveFactor"],
        }
    return result


def pixels(path):
    import numpy as np
    from PIL import Image

    output = {}
    for light, view in (("studio", "face"), ("dim", "port")):
        frames = [
            np.array(
                Image.open(path / (version + "-" + view + ".png")).convert("RGB"),
                dtype=float,
            )
            for version in ("r11", "r12")
        ]
        assert all(f.shape == (400, 640, 3) for f in frames)
        delta = abs(frames[1] - frames[0])
        assert delta[40:352, 28:61].max() == 0
        vals = [(f[59:340, 93:547] @ [0.2126, 0.7152, 0.0722]) for f in frames]
        q = [np.percentile(v, [1, 10, 50, 90, 99]).round(2).tolist() for v in vals]
        if light == "dim":
            assert q[1][2] > q[0][2] + 50 and q[1][-1] - q[1][0] > 70
        else:
            assert delta[59:340, 93:547].max() <= 3
        output[light] = {
            "lumaPercentiles": [1, 10, 50, 90, 99],
            "r11": q[0],
            "r12": q[1],
            "bezelMaxChannelDelta": 0,
        }
    return output


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before", type=Path)
    p.add_argument("after", type=Path)
    p.add_argument("--photos", type=Path)
    args = p.parse_args()
    report = {"models": compare(args.before, args.after)}
    if args.photos:
        report["screenPixels"] = pixels(args.photos)
    print(json.dumps(report, indent=2))
