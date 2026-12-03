"""Build the R12 workbench and its relocatable models from a verified R11 release."""

import argparse
import json
from pathlib import Path
import re
import shutil
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import numpy as np

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path.insert(0, str(LAB))
from lab09.build import (
    legacy_pack,
    read_json,
    run,
    sha,
    stage_renderer,
    triangles,
    validate_gltf,
    write_json,
)
from lab10.build import rest_anchors
from lab10.runtime import stream


def prepare_stage(out, overlays=()):
    from lab09.immersive.prepare import prepare as walk
    from lab09.chamber.prepare import prepare as chamber
    from lab09.shadows.prepare import prepare as shadows
    from lab09.reference.prepare import prepare as reference
    from lab10.runtime.mounts import prepare as mounts
    from lab10.runtime.prepare import prepare as motion
    from lab10.lights.prepare import prepare as lights

    stage = stage_renderer(out, [walk, chamber, shadows, reference])
    for patch in [mounts, motion, lights, stream.prepare, *overlays]:
        patch(stage)
    page = stage / "ui/index.html"
    page.write_text(page.read_text().replace("R10", "R12.3"))
    app = stage / "ui/app.js"
    text = app.read_text().replace("'_R10.glb'", "'_R12.glb'")
    # R11 used the R10 workspace key. Import saved placements on first open.
    text = text.replace(
        "const bagKey='flex-lab-r10-workspace-1'",
        "const bagKey='flex-lab-r12-workspace-1'",
    )
    text = text.replace(
        "localStorage.getItem(bagKey) ?? localStorage.getItem('flex-lab-r09-workspace-1')",
        "localStorage.getItem(bagKey) ?? localStorage.getItem('flex-lab-r10-workspace-1') ?? localStorage.getItem('flex-lab-r09-workspace-1')",
    )
    app.write_text(text)
    if not (stage / "node_modules/esbuild").is_dir():
        run("npm", "ci", "--no-audit", "--no-fund", cwd=stage)
    return stage


def fill_catalog(stage, rows):
    path = stage / "pack/catalog.json"
    catalog = read_json(path)
    assets = {r["id"]: r for r in rows}
    for entry in catalog:
        row = assets[entry["id"]]
        entry["clips"] = row["clips"]
        scene = next(
            (root["spec"] for root in row["motionRoots"] if root["root"] == "scene"),
            None,
        )
        if scene:
            entry["motion"] = {
                "initialState": scene["initialState"],
                "actions": [
                    {
                        "id": a["id"],
                        "label": a["label"],
                        "requires": a.get("requires", {}),
                    }
                    for a in scene["actions"]
                ],
            }
    write_json(path, catalog)


def motion_roots(doc):
    scene = doc["scenes"][doc.get("scene", 0)]
    owners = [("scene", scene), *((n.get("name", ""), n) for n in doc.get("nodes", []))]
    return [
        {"root": name, "spec": node["extras"]["fdt_module_motion"]}
        for name, node in owners
        if "fdt_module_motion" in node.get("extras", {})
    ]


def verify_datums(aid, doc, original):
    from lab12.supports.surface import LIFT
    from lab12.door.surface import UPPER, LOWER

    installed = set()
    if aid == "room":
        root = next(
            i
            for i, n in enumerate(doc["nodes"])
            if n.get("name") == "FLEX_BENCH_INSTALLATION"
        )
        pending = [root]
        while pending:
            index = pending.pop()
            installed.add(index)
            pending.extend(doc["nodes"][index].get("children", []))
    updated = rest_anchors(doc)
    for idx, (name, old_matrix) in original.items():
        if idx not in updated or updated[idx][0] != name:
            raise ValueError(f"{aid}: missing original datum {name}")
        actual = updated[idx][1]
        expected = old_matrix.copy()
        if idx in installed:
            expected[1, 3] += LIFT
        if name in {
            UPPER.replace("_X", "_AXIS_ANCHOR"),
            LOWER.replace("_X", "_AXIS_ANCHOR"),
        }:
            # These two hinge barrels are deliberately recentered on the CAD axes.
            if (
                not np.isfinite(actual).all()
                or np.linalg.norm(actual[:3, 3] - expected[:3, 3]) > 0.020
            ):
                raise ValueError(f"{aid}: invalid hinge relocation {name}")
            expected[:3, 3] = actual[:3, 3]
        if not np.allclose(actual, expected, atol=0.000002, rtol=0):
            raise ValueError(f"{aid}: installation datum moved: {name}")
    return len(original)


def build_models(base, out, layers):
    pack = legacy_pack()
    base_file = base / "assets-r11.json"
    manifest = read_json(base_file)
    if manifest["revision"] != "R11":
        raise ValueError("Expected R11 assets")
    rows = []
    for old in manifest["assets"]:
        aid = old["id"]
        rel = "models/" + aid + ".glb"
        if old["model"] != rel or ".." in Path(aid).parts:
            raise ValueError("Invalid model path " + aid)
        src = base / rel
        target = out / rel
        data = src.read_bytes()
        if sha(data) != old["sha256"]:
            raise ValueError("R11 input hash differs: " + aid)
        row = {**old, "r11Sha256": old["sha256"], "r12Layers": []}
        doc, binary = pack.read_glb(src)
        original = rest_anchors(doc)
        clip_names = {a["name"] for a in doc.get("animations", [])}

        def fingerprint():
            return (sha(pack.compact(doc).encode()), sha(binary))

        previous = fingerprint()
        for name, layer in layers:
            doc, binary = layer(doc, binary, aid)
            version = fingerprint()
            if previous != version:
                row["r12Layers"].append(name)
            previous = version
        if row["r12Layers"]:
            validate_gltf(doc, binary)
            row["verifiedR11Datums"] = verify_datums(aid, doc, original)
            row["clips"] = [a["name"] for a in doc.get("animations", [])]
            if not clip_names.issubset(row["clips"]) or len(set(row["clips"])) != len(
                row["clips"]
            ):
                raise ValueError("Lost or duplicate clip " + aid)
            row["motionRoots"] = motion_roots(doc)
            data = pack.encode_glb(pack.compact(doc), binary)
            row.update(sha256=sha(data), bytes=len(data), triangles=triangles(doc))
            print(aid, row["r12Layers"], row["bytes"] - old["bytes"], flush=True)
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_suffix(".partial")
        temp.write_bytes(data)
        temp.replace(target)
        rows.append(row)
    index = {
        "revision": "R12",
        "release": "R12.3",
        "r11ManifestSHA256": sha(base_file.read_bytes()),
        "studioHDRSha256": manifest["studioHDRSha256"],
        "assets": rows,
    }
    write_json(out / "assets-r12.json", index)
    return index


def stream_page(out, stage, index, photo):
    (stage / "pack/cache").mkdir(parents=True, exist_ok=True)
    fragment = stream.fragment(out, stage, index["assets"], index["studioHDRSha256"])
    run(sys.executable, stage / "ui/build.py", "--pack", fragment, "--photo", photo)
    shutil.copyfile(
        stage / "output/Flex_Lab_R08.html", out / "Flex_Lab_R12_Stream.html"
    )


def offline_page(out, stage, photo, repack):
    report = out / "pack-verification.json"
    fragment = stage / "pack/cache/assets.fragment"
    if repack:
        run(
            sys.executable,
            stage / "pack/build.py",
            "--published",
            "--base",
            out / "models",
            "--patched",
            stage / "patched/models",
            "--fragment",
            fragment,
            "--report",
            report,
        )
    run(sys.executable, stage / "ui/build.py", "--pack", fragment, "--photo", photo)
    page = out / "Flex_Lab_R12.html"
    shutil.copyfile(stage / "output/Flex_Lab_R08.html", page)
    run(
        sys.executable,
        stage / "pack/verify.py",
        "--fragment",
        page,
        "--report",
        report,
        "--models",
        out / "models",
    )


def release_files(out, index):
    text = (
        (LAB / "lab10/extract_models.py")
        .read_text()
        .replace("R10", "R12")
        .replace("assets-r10.json", "assets-r12.json")
    )
    (out / "extract_models.py").write_text(text)
    docs_root = "https://github.com/SGHY-IVD/flex-twin-studio/blob/feature/flex-lab-r12-immersive-deck/workbenches/flex-lab/lab12/"
    notes = re.sub(
        r"\]\(((?!https?:)[a-zA-Z][^)]*)\)",
        lambda m: "](" + docs_root + m[1] + ")",
        (HERE / "README.md").read_text(),
    )
    common = ["Flex_Lab_R12_Stream.html", "assets-r12.json"]
    window_updates = [r for r in index["assets"] if "view-windows" in r["r12Layers"]]
    all_updates = [r for r in index["assets"] if r["r12Layers"]]
    for archive_name, files, manifest in [
        (
            "Flex_Lab_R12_3_Offline.zip",
            common + ["Flex_Lab_R12.html", "extract_models.py"],
            [],
        ),
        (
            "Flex_Lab_R12_Updated_Assets.zip",
            [r["model"] for r in all_updates],
            all_updates,
        ),
        ("Flex_Lab_R12_3_Viewer_Update.zip", common, []),
        (
            "Flex_Lab_R12_3_Window_Update.zip",
            common + [r["model"] for r in window_updates],
            window_updates,
        ),
    ]:
        archive = out / archive_name

        def put(z, name, data):
            member = ZipInfo(name, date_time=(2026, 12, 2, 0, 0, 0))
            member.external_attr = 0o100644 << 16
            z.writestr(member, data, compress_type=ZIP_DEFLATED, compresslevel=6)

        with ZipFile(archive, "w") as z:
            for name in files:
                put(z, name, (out / name).read_bytes())
            put(z, "README.md", notes)
            put(
                z,
                "THIRD_PARTY_LICENSES.txt",
                (LAB / "lab08/ui/THIRD_PARTY_LICENSES.txt").read_bytes(),
            )
            if manifest:
                put(
                    z,
                    "manifest.json",
                    json.dumps(manifest, ensure_ascii=False, indent=1),
                )
    # Keep the original R12 build output name for existing release tooling.
    shutil.copyfile(
        out / "Flex_Lab_R12_3_Offline.zip", out / "Flex_Lab_R12_Offline.zip"
    )


def renderer_overlays():
    from lab12.panels.prepare import prepare as panel_controls
    from lab12.door.prepare import prepare as door_rig
    from lab12.supports.prepare import prepare as supports_runtime
    from lab12.lighting.prepare import prepare as lighting

    from lab12.windows.prepare import prepare as view_windows
    from lab12.startup.prepare import prepare as startup
    from lab12.arrival.prepare import prepare as arrival
    from lab12.arrival_lights.prepare import prepare as arrival_lights
    from lab12.deck_config.backend import prepare as deck_config
    from lab12.deck_hud.prepare import prepare as deck_hud
    from lab12.deck_cue.prepare import prepare as deck_cue
    from lab12.touch.prepare import prepare as touch_controls

    return [door_rig, panel_controls, supports_runtime, lighting, view_windows, startup,
            arrival, arrival_lights, deck_config, deck_hud, deck_cue, touch_controls]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, default=LAB / "lab11/out")
    p.add_argument("--out", type=Path, default=HERE / "out")
    p.add_argument("--models-only", action="store_true")
    p.add_argument("--reuse-models", action="store_true")
    p.add_argument("--stream-only", action="store_true")
    p.add_argument("--reuse-pack", action="store_true")
    p.add_argument("--photo", type=Path, default=HERE / "review/scene.jpg")
    a = p.parse_args()
    base, out = a.base.resolve(), a.out.resolve()
    if (
        out == base
        or out in [LAB, HERE]
        or (out / "models").resolve() == (base / "models").resolve()
    ):
        p.error("Use a separate output directory")
    if not (base / "models/room.glb").exists():
        run(sys.executable, base / "extract_models.py")
    out.mkdir(parents=True, exist_ok=True)
    from lab12.panels.surface import apply as panels
    from lab12.identity.surface import apply as identity
    from lab12.door.surface import apply as door
    from lab12.supports.surface import apply as supports
    from lab12.caddies.surface import apply as caddies
    from lab12.lighting.surface import apply as materials
    from lab12.silver.surface import apply as silver
    from lab12.windows.surface import apply as windows

    layers = [
        ("panels", panels),
        ("identity", identity),
        ("door", door),
        ("supports", supports),
        ("room-finishes", materials),
        ("caddies", caddies),
        ("silver", silver),
        ("view-windows", windows),
    ]
    index = (
        read_json(out / "assets-r12.json")
        if a.reuse_models
        else build_models(base, out, layers)
    )
    # R12.3 changes the renderer only. R12.1 and R12.3 use identical GLBs.
    if a.reuse_models and index.get("release") in {"R12.1", "R12.2"}:
        index["release"] = "R12.3"
        write_json(out / "assets-r12.json", index)
    if index.get("release") != "R12.3":
        raise ValueError(
            "Rebuild the window materials before reusing the model directory"
        )
    if a.models_only:
        return
    stage = prepare_stage(out, renderer_overlays())
    fill_catalog(stage, index["assets"])
    hdr = base / "studio.hdr"
    if sha(hdr.read_bytes()) != index["studioHDRSha256"]:
        raise ValueError("Invalid studio HDR")
    shutil.copyfile(hdr, out / "studio.hdr")
    stream_page(out, stage, index, a.photo)
    if not a.stream_only:
        offline_page(out, stage, a.photo, not a.reuse_pack)
        release_files(out, index)


if __name__ == "__main__":
    main()
