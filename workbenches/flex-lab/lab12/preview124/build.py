"""Build the offline asset review from the verified R12.3 assembly."""
import argparse
from pathlib import Path
import shutil
import sys
import numpy as np

LAB = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(LAB))
from lab12 import build as workbench
from lab10.build import rest_anchors
from lab09.build import legacy_pack, read_json, sha, triangles, validate_gltf, write_json


def check_mechanisms(before, previous_anchors, doc):
    if before != doc.get("animations", []):
        raise ValueError("The review must preserve the authored animation tracks")
    after = rest_anchors(doc)
    for i, (name, matrix) in previous_anchors.items():
        if i not in after or after[i][0] != name or not np.allclose(matrix, after[i][1], rtol=0, atol=2e-6):
            raise ValueError(f"Original mounting datum moved: {name}")


def revise_models(source, destination):
    from copy import deepcopy
    from lab12.hardware_finishes.surface import apply as finishes
    from lab12.stack_finish.surface import apply as window
    from lab12.frame_alignment.surface import apply as frame

    index = read_json(source / "assets-r12.json")
    if index["release"] != "R12.3":
        raise ValueError("Expected an extracted R12.3 release")
    pack = legacy_pack()
    changed = []
    for row in index["assets"]:
        aid = row["id"]
        original = source / row["model"]
        target = destination / row["model"]
        if target.resolve() == original.resolve():
            raise ValueError("Use a separate directory for this review")
        data = original.read_bytes()
        if sha(data) != row["sha256"]:
            raise ValueError(f"Modified input model: {aid}")
        doc, binary = pack.read_glb(original)
        anchors = rest_anchors(doc)
        animations = deepcopy(doc.get("animations", []))
        layers = []
        fingerprint = (sha(pack.compact(doc).encode()), sha(binary))
        for name, apply in [("hardware-finishes", finishes), ("stack-window", window), ("frame-alignment", frame)]:
            doc, binary = apply(doc, binary, aid)
            after = (sha(pack.compact(doc).encode()), sha(binary))
            if fingerprint != after:
                layers.append(name)
                fingerprint = after
        if layers:
            validate_gltf(doc, binary)
            check_mechanisms(animations, anchors, doc)
            data = pack.encode_glb(pack.compact(doc), binary)
            row.update(r123Sha256=row["sha256"], sha256=sha(data), bytes=len(data), triangles=triangles(doc),
                       reviewLayers=layers, verifiedR123Datums=len(anchors))
            changed.append(aid)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    index["release"] = "R12.4"
    write_json(destination / "assets-r12.json", index)
    print(f"Reviewed {len(index['assets'])} models, changed {len(changed)} portable GLBs", flush=True)
    return index


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--models-only", action="store_true")
    parser.add_argument("--reuse-models", action="store_true")
    args = parser.parse_args()
    source, out = args.base.resolve(), args.out.resolve()
    if source == out:
        parser.error("Select a separate review directory")
    out.mkdir(parents=True, exist_ok=True)
    index = read_json(out / "assets-r12.json") if args.reuse_models else revise_models(source, out)
    if index["release"] != "R12.4":
        raise ValueError("R12.4 model manifest required")
    if args.models_only:
        return
    from lab12.stack_finish.prepare import prepare as stack_reflection
    from lab12.frame_alignment.prepare import prepare as expansion_cover

    stage = workbench.prepare_stage(out, [*workbench.renderer_overlays(), stack_reflection, expansion_cover])
    page = stage / "ui/index.html"
    page.write_text(page.read_text().replace("R12.3", "R12.4"))
    workbench.fill_catalog(stage, index["assets"])
    if sha((source / "studio.hdr").read_bytes()) != index["studioHDRSha256"]:
        raise ValueError("Lighting environment differs from the source release")
    shutil.copyfile(source / "studio.hdr", out / "studio.hdr")
    photo = Path(__file__).with_name("scene.jpg")
    workbench.stream_page(out, stage, index, photo)
    workbench.offline_page(out, stage, photo, repack=True)


if __name__ == "__main__":
    main()
