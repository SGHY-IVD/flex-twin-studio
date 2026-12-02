"""Check every R11 material assignment against the R12 silver finish and summarize the live maps."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lab09.build import legacy_pack
from lab12.silver.surface import apply, profile


def texture(doc, data, info):
    image = doc["images"][doc["textures"][info["index"]]["source"]]
    view = doc["bufferViews"][image["bufferView"]]
    start = view.get("byteOffset", 0)
    return data[start : start + view["byteLength"]]


def roughness_stats(doc, data, mat):
    pbr = mat["pbrMetallicRoughness"]
    val = pbr.get("roughnessFactor", 1.0)
    if "metallicRoughnessTexture" in pbr:
        image = Image.open(BytesIO(texture(doc, data, pbr["metallicRoughnessTexture"])))
        val = np.asarray(image)[:, :, 1].astype(float) * val / 255
    return dict(
        zip(
            ("p05", "median", "p95"),
            np.round(np.percentile(val, [5, 50, 95]), 4).tolist(),
        )
    )


def run(base, out, report):
    pack = legacy_pack()
    index = json.loads((out / "assets-r12.json").read_bytes())
    substrates = defaultdict(set)
    summary = Counter()
    live_names = set()
    measures = {}
    for row in index["assets"]:
        aid = row["id"]
        old, data = pack.read_glb(base / row["model"])
        new, raw = pack.read_glb(out / row["model"])
        touched = False
        for mesh in new["meshes"]:
            for p in mesh["primitives"]:
                if "material" not in p:
                    continue
                mat = new["materials"][p["material"]]
                name = mat["name"]
                live_names.add(name)
                kind = profile(mat)
                if not kind:
                    continue
                assert mat.get("extras", {}).get("r12Surface") == kind, (aid, name)
                touched = True
                substrates[kind].add(aid)
                summary[kind] += 1
                if name not in measures:
                    oldmat = next(
                        (m for m in old["materials"] if m["name"] == name), None
                    )
                    if oldmat is not None:
                        measures[name] = {
                            "profile": kind,
                            "before": roughness_stats(old, data, oldmat),
                            "after": roughness_stats(new, raw, mat),
                        }
        assert touched == ("silver" in row["r12Layers"]), aid
        # Validate the material-only layer directly. Other R12 layers are allowed
        # to move/rebuild chassis parts; this layer must preserve their asset data.
        attrs = lambda d: [
            [p["attributes"] for p in m["primitives"]] for m in d["meshes"]
        ]
        before = json.dumps([old["nodes"], old.get("animations"), attrs(old)])
        ao = {
            i: texture(old, data, m["occlusionTexture"])
            for i, m in enumerate(old["materials"])
            if "occlusionTexture" in m
        }
        old, patched = apply(old, data, aid)
        assert before == json.dumps([old["nodes"], old.get("animations"), attrs(old)])
        assert all(
            texture(old, patched, old["materials"][i]["occlusionTexture"]) == image
            for i, image in ao.items()
        )
        state = sha256(json.dumps(old).encode()).digest()
        second, repeated = apply(old, patched, aid)
        assert (
            patched == repeated
            and sha256(json.dumps(second).encode()).digest() == state
        )
    changed = sorted(set.union(*substrates.values()))
    output = {
        "checkedGLBs": len(index["assets"]),
        "liveMaterialNames": len(live_names),
        "silverGLBs": len(changed),
        "primitivesBySubstrate": dict(sorted(summary.items())),
        "assetsBySubstrate": {k: len(v) for k, v in sorted(substrates.items())},
        "roughness": dict(sorted(measures.items())),
        "silverAssets": changed,
    }
    report.write_text(json.dumps(output, indent=2) + "\n")
    print(
        json.dumps(
            {k: v for k, v in output.items() if k not in ("roughness", "silverAssets")}
        )
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ("base", "out", "report"):
        cli.add_argument(arg, type=Path)
    a = cli.parse_args()
    run(a.base, a.out, a.report)
