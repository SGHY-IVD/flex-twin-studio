"""Check the twenty-one reusable hardware assets and probe the new physical recesses."""
import argparse
import json
from copy import deepcopy
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from lab08.pack.build import compact, read_glb
from lab09.build import sha, triangles, validate_gltf
from lab10.build import rest_anchors
from lab11.wide.geometry import values
from lab12.refine125.auxiliary.surface import CHANGED, HEPA, LID, MANIFOLDS, PUMP, READER, apply


COMMON = {f"R03/vacuum/common/vacuum_{k}" for k in
          ("control_box", "waste_carboy", "carboy_holder", "support_grid_96", "support_grid_384")}
QC = {f"R03/vacuum/QC/vacuum_{k}" for k in
      ("module_v1", "collar_short", "collar_tall", "spacer_3_2mm", "spacer_5_2mm",
       "spacer_7_25mm", "spacer_12_8mm", "hose_routing_example")}
LEGACY = {f"R03/vacuum/v10.1.0/vacuum_{k}" for k in
          ("module_v1", "collar_short", "collar_tall", "legacy_spacer_short", "legacy_spacer_tall")}
SCOPE = COMMON | QC | LEGACY | {HEPA, READER, LID}


def mesh(doc, nodes, name):
    return doc["meshes"][nodes[name]["mesh"]]


def mats(doc, nodes, name):
    return [doc["materials"][p["material"]]["name"] for p in mesh(doc, nodes, name)["primitives"]]


def depths(doc, binary, mesh_, axis, uv):
    other = [j for j in range(3) if j != axis]
    hits = []
    for prim in mesh_["primitives"]:
        points = values(doc, binary, prim["attributes"]["POSITION"])
        indices = values(doc, binary, prim["indices"]).reshape(-1, 3)
        a, b, c = points[indices].transpose(1, 0, 2)
        u, v = b-a, c-a
        a0, a1 = other
        det = u[:, a0]*v[:, a1] - u[:, a1]*v[:, a0]
        valid = abs(det) > 1e-13
        det = np.where(valid, det, 1)
        q0, q1 = uv[0]-a[:, a0], uv[1]-a[:, a1]
        f = (q0*v[:, a1]-q1*v[:, a0])/det
        g = (u[:, a0]*q1-u[:, a1]*q0)/det
        valid &= (f >= -1e-6) & (g >= -1e-6) & (f+g <= 1.000001)
        hits.extend((a[:, axis]+f*u[:, axis]+g*v[:, axis])[valid])
    return np.asarray(hits)


def check_surfaces(doc, binary, aid):
    nodes = {n.get("name"): n for n in doc["nodes"]}
    motion = doc["scenes"][0].get("extras", {}).get("fdt_module_motion", {})
    if aid == HEPA:
        assert set(mats(doc, nodes, "ENCLOSURE_SIDE_WRAP_MESH")) == {"R124_HARDWARE_SILVER"}
        assert mats(doc, nodes, "SERVICE_COVER_MESH") == ["R124_HARDWARE_BLACK"]
        for button, lamp in (("FAN_BUTTON", "FAN"), ("UV_LIGHT_BUTTON", "UV")):
            assert mats(doc, nodes, button+"_MESH") == ["R125_AUX_STAINLESS"]
            assert mats(doc, nodes, button+"_LIGHT_RING_MESH") == [f"R10_HEPA_{lamp}_LENS"]
        assert "R125_AUX_PANEL_INK" in mats(doc, nodes, "FRONT_BUTTON_ESCUTCHEON_MESH")
        for side in ("LEFT", "RIGHT"):
            for end in ("FRONT", "REAR"):
                prefix = f"SERVICE_{side}_{end}"
                key, rim, tab = [nodes[prefix + "_"+k+"_MESH"] for k in ("KEY", "RIM", "TAB")]
                p = doc["meshes"][key["mesh"]]["primitives"][0]
                xyz = values(doc, binary, p["attributes"]["POSITION"])
                floor = xyz[:, 1].min()
                throat = xyz[abs(xyz[:, 1]-floor) < 1e-7]
                assert np.isclose(np.ptp(throat[:, 0]), .0025, atol=1e-7)
                assert np.isclose(np.ptp(xyz[:, 1]), .00095, atol=1e-7)
                assert mats(doc, nodes, tab["name"]) == ["R124_HARDWARE_BLACK"]
                for support in (rim, tab):
                    hits = depths(doc, binary, doc["meshes"][support["mesh"]], 1, (.00017, .00013))
                    assert np.max(hits)+support["translation"][1] < floor+key["translation"][1]
        assert len(doc["animations"]) == 6
        carriers = {doc["nodes"][ch["target"]["node"]]["name"]
                    for clip in doc["animations"] for ch in clip["channels"]}
        assert carriers == {"FILTER_SERVICE_COVER", "H14_FILTER", "MESH_PREFILTER"}
    if aid == READER:
        for i in (1, 2):
            assert mats(doc, nodes, f"CONNECTOR_{i}_CONTACTS_MESH") == ["R125_AUX_CONTACT_PLATING"]
        assert "R125_AUX_PANEL_INK" in mats(doc, nodes, "DETECTOR_SEAT_MESH")
        transfer = [a["transfer"] for a in motion["actions"]]
        assert [a["assetId"] for a in transfer] == [LID, LID]
        assert [a["destinationAnchor"] for a in transfer] == ["LID_DOCK_ORIGIN_ANCHOR",
                                                               "READER_LID_SEATED_ORIGIN_ANCHOR"]
    if aid == LID:
        assert mats(doc, nodes, "ILLUMINATION_COVER_MESH") == ["R124_HARDWARE_BLACK"]
        assert mats(doc, nodes, "ILLUMINATION_HOUSING_MESH") == ["R124_HARDWARE_SILVER"]
        assert mats(doc, nodes, "ILLUMINATION_LABEL_MESH") == ["R125_AUX_PANEL_INK"]
        assert mats(doc, nodes, "ILLUMINATION_STATUS_LIGHT_MESH") == ["R10_READER_STATUS_LENS"]
        cap = mesh(doc, nodes, "ILLUMINATION_COVER_MESH")
        prim = cap["primitives"][0]
        top = doc["accessors"][prim["attributes"]["POSITION"]]["max"][1]
        for x in np.linspace(-.0101, .0101, 25):
            for z in np.linspace(-.0013, .0027, 7):
                assert np.isclose(max(depths(doc, binary, cap, 1, (x, z))), top, atol=1e-7)
    if aid in MANIFOLDS or aid == PUMP:
        pump = aid == PUMP
        body = nodes["PUMP_HOSE_NOZZLE_MESH" if pump else "MANIFOLD_COUPLER_BRASS_MESH"]
        bore = nodes["PUMP_HOSE_BORE_MESH" if pump else "MANIFOLD_COUPLER_BORE_MESH"]
        sign = 1 if pump else -1
        body_mesh = doc["meshes"][body["mesh"]]
        bounds = doc["accessors"][body_mesh["primitives"][0]["attributes"]["POSITION"]]
        front = sign * (bounds["max" if pump else "min"][2]+body["translation"][2])
        uv = (.00023, .00011)
        wall = depths(doc, binary, body_mesh, 2, uv)
        floor = depths(doc, binary, doc["meshes"][bore["mesh"]], 2, uv)
        floor_depth = front-max(sign*(floor+bore["translation"][2]))
        assert np.isclose(floor_depth, .0020 if pump else .0017, atol=2e-7)
        assert max(sign*(wall+body["translation"][2])) < front-floor_depth
        if not pump:
            for item in motion["actions"]:
                if item.get("transfer"):
                    assert {path.rsplit("/", 1)[0] for path in item["transfer"]["assetIds"]} == {aid.rsplit("/", 1)[0]}
        else:
            assert mats(doc, nodes, "PUMP_LED_DIFFUSER_MESH") == ["R10_VACUUM_STATUS_LENS"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path, help="directory containing assets-r12.json and models/")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    manifest = json.loads((args.release/"assets-r12.json").read_text())
    rows = [r for r in manifest["assets"] if r["id"].startswith(("R03/vacuum/", "R03/hepa/")) or
            "absorbance" in r["id"]]
    assert {r["id"] for r in rows} == SCOPE and len(rows) == len(SCOPE)
    result = []
    for row in rows:
        aid = row["id"]
        source = args.release/row["model"]
        assert sha(source.read_bytes()) == row["sha256"]
        doc, binary = read_glb(source)
        before = deepcopy(doc)
        anchors = rest_anchors(doc)
        doc, data = apply(doc, binary, aid)
        validate_gltf(doc, data)
        assert doc["nodes"] == before["nodes"] and doc["scenes"] == before["scenes"]
        assert doc.get("animations", []) == before.get("animations", [])
        assert data[:len(binary)] == binary
        after = rest_anchors(doc)
        assert after.keys() == anchors.keys()
        assert all(name == after[i][0] and np.array_equal(mat, after[i][1]) for i, (name, mat) in anchors.items())
        revised = (compact(doc), data)
        assert (revised != (compact(before), binary)) == (aid in CHANGED)
        repeat, repeat_b = apply(doc, data, aid)
        assert (compact(repeat), repeat_b) == revised
        check_surfaces(doc, data, aid)
        result.append({"asset": aid, "changed": aid in CHANGED, "anchors": len(anchors),
                       "trianglesBefore": triangles(before), "trianglesAfter": triangles(doc)})
    report = {"baseline": manifest["release"], "assets": len(result), "changed": len(CHANGED),
              "anchors": sum(r["anchors"] for r in result), "results": result}
    if args.output:
        args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False)+"\n")
    print(f'{len(result)} assets, {len(CHANGED)} specialized revisions, {report["anchors"]} stable rest anchors')


if __name__ == "__main__":
    main()
