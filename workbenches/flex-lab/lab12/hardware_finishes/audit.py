"""Audit the release GLB set against the hardware finish pass and export a per-asset table."""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import csv
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lab11.wide.geometry import values
from lab12.hardware_finishes.surface import apply, FINISHES

IMAGES = "https://docs.opentrons.com/flex/images/"
DECK = "https://docs.opentrons.com/flex/system-description/robot/"
CADDIES = "https://docs.opentrons.com/flex/modules/caddy/"
PRODUCTS = "https://opentrons.com/products/categories/modules"
BROCHURE = "https://insights.opentrons.com/hubfs/Products/Flex/Opentrons%20Flex%20Brochure.pdf"
PIPETTES = "https://docs.opentrons.com/flex/system-description/pipettes/"
LABWARE = "https://labware.opentrons.com/"
PHOTO = {
    "flex_heater_shaker": "caddy-heater-shaker.png",
    "temperature_module_v2": "caddy-temperature-module.png",
    "flex_thermocycler": "caddy-thermocycler.png",
    "absorbance": "plate-reader-hero-lid-off.png",
    "flex_magnetic": "magnetic-block.png",
    "flex_hepa": "hepa-uv-hero.png",
    "flex_gripper": "gripper-components.png",
}


def basis(aid):
    name = aid.rsplit("/", 1)[-1]
    for key, image in PHOTO.items():
        if key in name:
            return IMAGES + image
    if "/pipette" in aid or "flex_pipette" in aid:
        return PIPETTES + " ; " + BROCHURE + "#page=5"
    if "/plates/" in aid:
        return DECK + " ; " + IMAGES + "staging-slot.png"
    if "/vacuum" in aid or "/stacker/" in aid or "/windows/" in aid:
        return PRODUCTS
    if "/room/" in aid:
        return "项目原创实验室环境，以现有资产材质定义核对"
    if aid.startswith("R04/"):
        return LABWARE
    return DECK


def review_note(aid, groups):
    if "/windows/" in aid:
        return "独立的堆栈侧窗修订另行处理。"
    if groups:
        return "按表列实体逐面赋值；未列的工作面、紧固件、灯、窗口和丝印沿用原分区。"
    if aid.startswith("R05/room/"):
        return "实验室家具、建筑或器皿，保留原有表面。"
    if aid.startswith(("R04/tips/", "R04/core/")):
        return "耗材本体、透明度、滤芯、托盘颜色和标识保留。"
    if aid.startswith(("R04/shaker/", "R04/temperature/")):
        return "热适配器工作面、管孔和校准/耗材部件保留专用基材。"
    if "/vacuum/" in aid:
        return "负压支架、真空密封、管路或内部接触面的独立选材保留。"
    return "核对实际使用的材质与部件用途，保留专用结构、耗材和功能表面。"


def read_glb(path):
    blob = path.read_bytes()
    length = int.from_bytes(blob[12:16], "little")
    return json.loads(blob[20:20 + length]), blob[28 + length:]


def check_geometry(before, after, old_bin, new_bin):
    assert before["nodes"] == after["nodes"]
    assert before.get("animations") == after.get("animations")
    assert before.get("skins") == after.get("skins")
    assert before.get("textures") == after.get("textures") and before.get("images") == after.get("images")
    assert before["materials"] == after["materials"][:len(before["materials"])]
    for source, target in zip(before["meshes"], after["meshes"], strict=True):
        old, new = source["primitives"], target["primitives"]
        if len(old) == len(new):
            for a, b in zip(old, new):
                assert {k: v for k, v in a.items() if k != "material"} == {k: v for k, v in b.items() if k != "material"}
        else:
            assert len(old) == 1 and all(p["attributes"] == old[0]["attributes"] for p in new)
            def triangles(doc, data, p):
                return [tuple(t) for t in values(doc, data, p["indices"]).reshape(-1, 3)]
            assert Counter(triangles(before, old_bin, old[0])) == Counter(t for p in new for t in triangles(after, new_bin, p))


def audit(base, output):
    manifest = json.loads((base / "assets-r12.json").read_bytes())
    output.mkdir(exist_ok=True, parents=True)
    rows = []
    totals = Counter()
    for asset in manifest["assets"]:
        aid = asset["id"]
        path = base / asset["model"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == asset["sha256"]
        source, blob = read_glb(path)
        applied, data = apply(deepcopy(source), blob, aid)
        check_geometry(source, applied, blob, data)
        copy, second = apply(deepcopy(applied), data, aid)
        assert copy == applied and second == data, aid
        all_used = set()
        groups = defaultdict(set)
        details = Counter()
        named = defaultdict(set)
        for node in applied["nodes"]:
            if "mesh" in node:
                named[node["mesh"]].add(node["name"])
        for mesh_id, mesh in enumerate(applied["meshes"]):
            if mesh_id not in named:
                continue
            for p in mesh["primitives"]:
                if "material" not in p:
                    continue
                material = applied["materials"][p["material"]]
                all_used.add(material["name"])
                kind = material.get("extras", {}).get("r124HardwareFinish")
                if kind is not None:
                    pbr = material["pbrMetallicRoughness"]
                    assert material.get("alphaMode", "OPAQUE") == "OPAQUE"
                    assert pbr["baseColorFactor"][-1] == 1
                    assert (pbr["metallicFactor"], pbr["roughnessFactor"]) == FINISHES[kind][1:]
                    normal = material.get("normalTexture")
                    if normal:
                        assert "TEXCOORD_" + str(normal.get("texCoord", 0)) in p["attributes"]
                    groups[kind].update(named[mesh_id])
                    details[kind] += 1
        if "/modules/temperature_module_v2_" in aid:
            assert {"CADDY_INBOARD_LIFT_HANDLE_MESH", "CADDY_OUTBOARD_LIFT_HANDLE_MESH"} <= groups["handle"]
            assert "CADDY_DECK_FRAME_MESH" in groups["deck"]
        if "/modules/flex_heater_shaker_module_" in aid:
            assert "CADDY_TOP_FRAME_MESH" in groups["deck"]
        if "/plates/flex_deck_tile_col_" in aid:
            assert "STANDARD_CHASSIS_MESH" in groups["deck"]
        if "/modules/opentrons_flex_lid_absorbance" in aid:
            assert "ILLUMINATION_COVER_MESH" in groups["silver"]
        if "/hepa/" in aid:
            assert "ENCLOSURE_SIDE_WRAP_MESH" in groups["silver"] & groups["black"]
        totals.update(details)
        rows.append({
            "资产ID": aid, "名称": asset["title"], "类别": asset["family"],
            "本层调整的绘制图元": sum(details.values()), "基准三角面": asset["triangles"],
            "赋值分区": " | ".join(k + " = " + ", ".join(sorted(v)) for k, v in sorted(groups.items())),
            "核对结果": review_note(aid, groups), "使用中的材质": ", ".join(sorted(all_used)), "核对依据": basis(aid),
        })
    assert len({r["资产ID"] for r in rows}) == len(manifest["assets"])
    with (output / "hardware-audit.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    counts = {
        "reviewedGLBs": len(rows), "changedByHardwareLayer": sum(r["本层调整的绘制图元"] > 0 for r in rows),
        "changedPrimitivesByFinish": dict(totals),
        "geometryAndAnimation": "same nodes, clips and triangle membership in every input GLB",
        "secondPassIdentical": True,
    }
    (output / "checks.json").write_text(json.dumps(counts, indent=2) + "\n")
    print(json.dumps(counts, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    audit(args.baseline, args.report)
