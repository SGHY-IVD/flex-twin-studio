"""Check material-slot registration, PBR, variants and the exact R12.4 scope boundary."""
import argparse
from collections import Counter
from copy import deepcopy
import csv
import hashlib
import json
from pathlib import Path
import sys

LAB = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(LAB))
from lab08.pack.build import read_glb
from lab12.refine125.build import hardware_group
from lab12.refine125.paint import CATALOG, PAINT, PALETTES, REGISTRY, VARIANTS, grain_png, linear_rgba
from lab12.stack_finish.verify import verify as check_apertures


def load_facts(base, out):
    old = {r["id"]:r for r in json.loads((base/"assets-r12.json").read_text())["assets"]}
    new = {r["id"]:r for r in json.loads((out/"assets-r12.json").read_text())["assets"]}
    assert old.keys() == new.keys()
    counts = Counter()
    archetypes = json.loads((REGISTRY/"flex-material-archetypes.json").read_text())["archetypes"]
    slots = {s for a in archetypes for s in a["slots"]}
    catalog = {t["id"]:t for t in CATALOG["tokens"]}
    assert len(catalog) == len(CATALOG["tokens"])
    expected_colors = {t["id"] for t in PAINT.values()}
    assert len({p["id"] for p in PALETTES["palettes"]}) == len(PALETTES["palettes"])
    assert all(set(v["colors"]) == expected_colors for v in VARIANTS)
    for asset, row in new.items():
        path = out / row["model"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"], asset
        if not hardware_group(asset):
            assert row == old[asset] and path.read_bytes() == (base/row["model"]).read_bytes(), asset
            counts["unchangedOutsideScope"] += 1
            continue
        counts["hardwareEntries"] += 1
        counts["hardwareChanged"] += int(row["sha256"] != old[asset]["sha256"])
        doc, data = read_glb(path)
        roles = set()
        paints = 0
        for mesh in doc["meshes"]:
            for pr in mesh["primitives"]:
                m = doc["materials"][pr["material"]]
                role = m.get("extras",{}).get("fdt_material_token")
                mappings = pr.get("extensions",{}).get("KHR_materials_variants",{}).get("mappings",[])
                if role:
                    assert role in catalog, (asset,role)
                    roles.add(role)
                if role not in expected_colors:
                    assert not mappings, (asset, m["name"])
                    continue
                paints += 1
                look = catalog[role]["appearance"]
                assert pr["extras"]["fdt_material_slot"] in slots
                pbr = m["pbrMetallicRoughness"]
                assert pbr["baseColorFactor"] == linear_rgba(look["color"])
                assert (pbr["metallicFactor"],pbr["roughnessFactor"]) == (look["metalness"],look["roughness"])
                info = pbr["metallicRoughnessTexture"]
                assert "TEXCOORD_"+str(info["texCoord"]) in pr["attributes"]
                view = doc["bufferViews"][doc["images"][doc["textures"][info["index"]]["source"]]["bufferView"]]
                start = view.get("byteOffset",0)
                assert data[start:start+view["byteLength"]] == grain_png()
                # Each variant can only change the display name and base colour.
                assert [v["variants"] for v in mappings] == [[i] for i in range(len(VARIANTS))]
                for mapping, preset in zip(mappings,VARIANTS):
                    candidate = deepcopy(m)
                    alt = doc["materials"][mapping["material"]]
                    candidate["name"] = alt["name"]
                    candidate["pbrMetallicRoughness"]["baseColorFactor"] = linear_rgba(preset["colors"][role])
                    assert candidate == alt, (asset, role, preset["id"])
                counts[role] += 1
        if paints:
            counts["variantAssets"] += 1
            ext = doc["extensions"]["KHR_materials_variants"]
            assert [v["extras"]["fdt_palette_id"] for v in ext["variants"]] == [p["id"] for p in VARIANTS]
        if asset.startswith("R03/plates/flex_deck_tile_col_"):
            assert "flex.paint.silver" in roles
    rows = list(csv.DictReader((out/"hardware-audit.csv").open(encoding="utf-8-sig")))
    counts["verifiedHardwareDatums"] = sum(int(r["datums"]) for r in rows)
    counts["verifiedHardwareClips"] = sum(int(r["clips"]) for r in rows)
    check_apertures(base/"models",out/"models",PAINT["black"]["appearance"]["roughness"])
    return dict(counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("--report",type=Path)
    args = parser.parse_args()
    facts = load_facts(args.base,args.out)
    print(json.dumps(facts,ensure_ascii=False,indent=2))
    if args.report:
        args.report.write_text(json.dumps(facts,ensure_ascii=False,indent=2)+"\n")
