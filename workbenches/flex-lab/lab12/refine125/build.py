"""Build the R12.5 hardware review, starting from R12.4 or a clean checkout."""

import argparse
from contextlib import contextmanager
from copy import deepcopy
import csv
import hashlib
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

LAB = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(LAB))
from lab09.build import legacy_pack, read_json, sha, triangles, validate_gltf, write_json
from lab10.build import rest_anchors
from lab11.wide.geometry import values
from lab12 import build as workbench
from lab12.preview124 import build as previous
from lab12.refine125 import paint

HOSTS = {"room", "R05/device/flex", "R03/robot/flex_robot_base_deck_rim_r02"}


def hardware_group(aid):
    if aid in HOSTS:
        return "主机与装机场景"
    if aid.startswith(("R03/robot/", "R04/pipette/")):
        return "工具与装配板"
    if aid.startswith("R03/modules/"):
        return "甲板模块及盖"
    if aid.startswith(("R03/chute/", "R03/plates/", "R03/windows/", "R03/stacker/")):
        return "甲板固定件与堆栈"
    if aid.startswith(("R03/vacuum/", "R03/hepa/")):
        return "真空、HEPA 与配件"
    if (aid.startswith(("R04/shaker/", "R04/temperature/opentrons_", "R04/other/opentrons_calibration_"))
            or aid.endswith(("/temperature_24_tube_block", "/opentrons_flex_deck_riser",
                             "/opentrons_flex_96_tiprack_adapter", "/stop_pendant"))):
        return "可复用硬件配件"
    return None


def motion_signature(doc, binary, pack):
    animations = doc.get("animations", [])
    digest = hashlib.sha256()
    tracks = set()
    targets = set()
    for clip in animations:
        for sampler in clip["samplers"]:
            tracks.update((sampler["input"], sampler["output"]))
        targets.update(c["target"]["node"] for c in clip["channels"] if "node" in c["target"])
    for idx in sorted(tracks):
        digest.update(pack.compact(doc["accessors"][idx]).encode())
        digest.update(values(doc, binary, idx).tobytes())
    parents = {child: i for i, node in enumerate(doc["nodes"]) for child in node.get("children", [])}
    # A moving child under a different pivot can pass a local keyframe check.
    chain = {}
    for idx in targets:
        while idx not in chain and idx is not None:
            node = doc["nodes"][idx]
            chain[idx] = (parents.get(idx), *(node.get(k) for k in ("name", "matrix", "translation", "rotation", "scale")))
            idx = parents.get(idx)
    return digest.digest(), chain, workbench.motion_roots(doc)


def embedded_labware(doc, binary, pack):
    """Fingerprint authored geometry, materials and pixels of pre-installed consumables."""
    pending = [i for i,n in enumerate(doc["nodes"]) if n.get("extras", {}).get("fdt_instance_id")
               in {"flat96", "tips", "deep96"}]
    meshes, accessors, materials, views = set(), set(), set(), set()
    digest = hashlib.sha256()
    while pending:
        node = doc["nodes"][pending.pop()]
        pending.extend(node.get("children", []))
        digest.update(pack.compact(node).encode())
        if "mesh" in node:
            meshes.add(node["mesh"])
    for i in sorted(meshes):
        mesh = doc["meshes"][i]
        digest.update(pack.compact(mesh).encode())
        for p in mesh["primitives"]:
            accessors.update(p["attributes"].values())
            if "indices" in p:
                accessors.add(p["indices"])
            materials.add(p["material"])
    for i in sorted(accessors):
        digest.update(pack.compact(doc["accessors"][i]).encode())
        views.add(doc["accessors"][i]["bufferView"])
    for i in sorted(materials):
        mat = doc["materials"][i]
        digest.update(pack.compact(mat).encode())
        for block in (mat, mat.get("pbrMetallicRoughness", {}), *mat.get("extensions", {}).values()):
            for name, info in block.items():
                if name.endswith("Texture") and isinstance(info, dict):
                    texture = doc["textures"][info["index"]]
                    digest.update(pack.compact(texture).encode())
                    views.add(doc["images"][texture["source"]]["bufferView"])
    for i in sorted(views):
        view = doc["bufferViews"][i]
        start = view.get("byteOffset", 0)
        digest.update(binary[start:start + view["byteLength"]])
    return digest.digest()


def layers():
    from lab12.frame_alignment.cover import upgrade as expansion_cover
    from lab12.refine125.auxiliary.surface import apply as auxiliary
    from lab12.refine125.chassis.surface import apply as chassis
    from lab12.refine125.host.surface import apply as host
    from lab12.refine125.stacker.surface import apply as stacker
    from lab12.refine125.thermal.surface import apply as thermal
    from lab12.refine125.thermocycler.surface import apply as cycler
    return [("chassis", chassis), ("host", host), ("thermal", thermal), ("thermocycler", cycler),
            ("stacker", stacker), ("auxiliary", auxiliary), ("paint", paint.apply), ("A1Cover", expansion_cover)]


def revise(source, out):
    index = read_json(source / "assets-r12.json")
    if index["release"] != "R12.4":
        raise ValueError("Expected R12.4")
    registry = layers()
    pack = legacy_pack()
    audit = []
    for row in index["assets"]:
        aid = row["id"]
        if row["model"] != "models/" + aid + ".glb" or ".." in Path(aid).parts:
            raise ValueError(f"Invalid catalog path for {aid}")
        src = source / row["model"]
        target = out / row["model"]
        raw = src.read_bytes()
        if sha(raw) != row["sha256"]:
            raise ValueError(f"Input hash differs for {aid}")
        group = hardware_group(aid)
        if group:
            doc, binary = pack.read_glb(src)
            anchors = rest_anchors(doc)
            clips = deepcopy(doc.get("animations", []))
            motion = motion_signature(doc, binary, pack)
            labware = embedded_labware(doc, binary, pack) if aid in HOSTS else None
            changed = []
            signature = (sha(pack.compact(doc).encode()), sha(binary))
            for name, apply in registry:
                doc, binary = apply(doc, binary, aid)
                after = (sha(pack.compact(doc).encode()), sha(binary))
                if after != signature:
                    changed.append(name)
                signature = after
            validate_gltf(doc, binary)
            previous.check_mechanisms(clips, anchors, doc)
            if motion != motion_signature(doc, binary, pack):
                raise ValueError(f"{aid}: original motion data, pivot chain or action contract changed")
            if labware is not None and labware != embedded_labware(doc, binary, pack):
                raise ValueError(f"{aid}: pre-installed consumables changed")
            old_sha, old_triangles = row["sha256"], row["triangles"]
            if changed:
                raw = pack.encode_glb(pack.compact(doc), binary)
                row.update(r124Sha256=old_sha, sha256=sha(raw), bytes=len(raw), triangles=triangles(doc),
                           r125Layers=changed)
            paints = {kind: 0 for kind in paint.PAINT}
            for mesh in doc["meshes"]:
                for p in mesh["primitives"]:
                    kind = doc["materials"][p["material"]].get("extras", {}).get("r125Paint")
                    if kind:
                        paints[kind] += 1
            audit.append(dict(asset=aid, group=group, layers="+".join(changed), datums=len(anchors),
                              clips=len(clips), silver=paints["silver"], black=paints["black"],
                              trianglesR124=old_triangles, trianglesR125=row["triangles"],
                              sha256R124=old_sha, sha256R125=row["sha256"]))
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_suffix(".partial")
        temp.write_bytes(raw)
        temp.replace(target)
    index["release"] = "R12.5"
    write_json(out / "assets-r12.json", index)
    with (out / "hardware-audit.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=audit[0])
        writer.writeheader()
        writer.writerows(audit)
    print(f"{len(index['assets'])} models, {len(audit)} hardware entries, "
          f"{sum(bool(r['layers']) for r in audit)} revised", flush=True)
    return index


@contextmanager
def base_folder(base):
    if base:
        yield base.resolve()
        return
    from lab12.pages.build import build as baseline
    with TemporaryDirectory(prefix="flex-r125-base-") as tmp:
        older = baseline(Path(tmp))
        source = Path(tmp) / "r124"
        source.mkdir()
        previous.revise_models(older, source)
        shutil.copyfile(older / "studio.hdr", source / "studio.hdr")
        yield source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, help="existing verified R12.4 build")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--models-only", action="store_true")
    parser.add_argument("--reuse-models", action="store_true")
    parser.add_argument("--photo", type=Path, default=Path(__file__).with_name("scene.jpg"))
    args = parser.parse_args()
    out = args.out.resolve()
    if args.base and out == args.base.resolve():
        parser.error("Choose a different destination from the R12.4 input")
    out.mkdir(parents=True, exist_ok=True)
    if args.reuse_models:
        index = read_json(out / "assets-r12.json")
    else:
        with base_folder(args.base) as source:
            index = revise(source, out)
            shutil.copyfile(source / "studio.hdr", out / "studio.hdr")
    if index["release"] != "R12.5" or sha((out / "studio.hdr").read_bytes()) != index["studioHDRSha256"]:
        raise ValueError("The release or lighting environment differs")
    if args.models_only:
        return
    from lab12.frame_alignment.prepare import prepare as expansion
    from lab12.stack_finish.prepare import prepare as reflection
    from lab12.refine125.thermal.surface import prepare as temperature_display
    from lab12.refine125.appearance import prepare as appearance
    stage = workbench.prepare_stage(out, [*workbench.renderer_overlays(), reflection, expansion, temperature_display, appearance])
    page = stage / "ui/index.html"
    page.write_text(page.read_text().replace("R12.3", "R12.5"))
    workbench.fill_catalog(stage, index["assets"])
    workbench.stream_page(out, stage, index, args.photo.resolve())
    workbench.offline_page(out, stage, args.photo.resolve(), repack=True)


if __name__ == "__main__":
    main()
