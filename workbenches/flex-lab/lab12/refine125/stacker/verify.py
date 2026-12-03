"""Check the serialized Stacker, deck clips, chute and removable panels against R12.4."""

import argparse
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lab08.pack.build import read_glb
from lab09.build import validate_gltf
from lab11.wide.geometry import values
from lab12.refine125.stacker.surface import CHUTE, CLIP_ASSETS, CLIP_NAMES, COVER, HUB, SHUTTLE, STACKER
from lab12.stack_finish.verify import COVER as ROW_COVER, PANEL as ROW_PANEL, ray_hits, triangles as wall_faces


def node(doc, name):
    return next(item for item in doc["nodes"] if item.get("name") == name)


def prims(doc, name):
    return doc["meshes"][node(doc, name)["mesh"]]["primitives"]


def faces(doc, data, primitive):
    xyz = values(doc, data, primitive["attributes"]["POSITION"])
    return xyz[values(doc, data, primitive["indices"]).reshape(-1, 3)]


def depths(tri, point, axes):
    """Intersect surface triangles along the third axis, keeping coordinates in metres."""
    a, b, depth = axes
    p = tri[:, 0]
    u, v = tri[:, 1] - p, tri[:, 2] - p
    det = u[:, a] * v[:, b] - u[:, b] * v[:, a]
    div = np.where(abs(det) > 1e-13, det, 1)
    x, y = point[0] - p[:, a], point[1] - p[:, b]
    s = (x * v[:, b] - y * v[:, a]) / div
    t = (u[:, a] * y - u[:, b] * x) / div
    hit = (abs(det) > 1e-13) & (s >= 0) & (t >= 0) & (s + t <= 1)
    return (p[:, depth] + s * u[:, depth] + t * v[:, depth])[hit]


def clips(before, after, asset):
    old, ob = before
    doc, data = after
    count = 0
    for n in doc["nodes"]:
        name = n.get("name", "")
        base = name.split(".")[0]
        if base not in CLIP_NAMES:
            continue
        old_node = node(old, name)
        assert old_node == n, (asset, name)
        source = prims(old, name)[0]
        body, metal = prims(doc, name)
        target = doc["materials"][body["material"]]
        assert target["extensions"]["KHR_materials_transmission"]["transmissionFactor"] > .7
        assert target["pbrMetallicRoughness"]["metallicFactor"] == 0
        fastener = doc["materials"][metal["material"]]
        assert fastener["name"] == "R125_DECK_CLIP_FASTENER" and "KHR_materials_transmission" not in fastener.get("extensions", {})
        old_xyz = values(old, ob, source["attributes"]["POSITION"])
        xyz = values(doc, data, body["attributes"]["POSITION"])[:len(old_xyz)]
        level = .0145 if base.startswith("STAGING_") else 0
        offset = .164 if base.startswith("STAGING_") else 0
        assert np.array_equal(xyz[:, (0, 2)], old_xyz[:, (0, 2)])
        assert np.allclose(xyz[old_xyz[:, 1] > level + .00441], old_xyz[old_xyz[:, 1] > level + .00441])
        assert abs(xyz[:, 1].min() - level + .00005) < 2e-6
        body_faces = faces(doc, data, body)
        metal_faces = faces(doc, data, metal)
        points = [(offset, -.086)] if "BLUE" in base else [(offset, 0), (offset + .128, 0), (offset + .128, -.086)]
        for x, z in points:
            central = (x + .0001, z + .00004)
            assert depths(body_faces, central, (0, 2, 1)).size == 0
            floor = depths(metal_faces, central, (0, 2, 1)).max()
            rim = depths(metal_faces, (x + .0021, z + .00005), (0, 2, 1)).max()
            assert level + .0023 < floor < rim - .00055 < level + .0035
            count += 1
    expected = 48 if asset in ("room", "R05/device/flex") else 8 if asset.endswith("flex_staging_area_right_slot") else 4
    assert count == expected, (asset, count)
    return count


def check_tower(before, after):
    old, ob = before
    doc, data = after
    assert old["animations"] == doc["animations"]
    action_set = doc["scenes"][0]["extras"]["fdt_module_motion"]
    assert action_set == old["scenes"][0]["extras"]["fdt_module_motion"]
    cycle = next(a for a in action_set["actions"] if a["id"] == "stacker-shuttle-cycle")
    assert cycle["requires"] == {"door": "closed"}
    tracks = {}
    for clip in doc["animations"]:
        for channel in clip["channels"]:
            name = doc["nodes"][channel["target"]["node"]]["name"]
            sample = clip["samplers"][channel["sampler"]]
            for index in (sample["input"], sample["output"]):
                assert np.array_equal(values(old, ob, index), values(doc, data, index))
            tracks[clip["name"], name] = values(doc, data, sample["output"])
    opening = tracks["Hopper_door", "LOADING_DOOR_HINGE"]
    closing = tracks["R10_Stacker_Close_Hopper_Door", "LOADING_DOOR_HINGE"]
    assert np.allclose(opening[[0, -1]], closing[[-1, 0]])
    for name, axis, travel in (("SHUTTLE_X_CARRIAGE", 0, .194), ("SHUTTLE_Z_PLATFORM", 1, .1395),
                               ("HOPPER_LATCH_1", 2, .0031), ("HOPPER_LATCH_2", 2, .0031)):
        vector = tracks["Shuttle_transfer", name]
        assert np.isclose(np.ptp(vector[:, axis]), travel, atol=.0001) and np.allclose(vector[0], vector[-1])


def check_shuttle(model):
    doc, data = model
    pallet = prims(doc, "SHUTTLE_ANODIZED_PALLET_MESH")[0]
    assert doc["materials"][pallet["material"]]["name"] == "MAT_FLEX_ALUMINUM_R06"
    tri = faces(doc, data, pallet)
    for x, z in ((-.044, .026), (.044, -.026)):
        assert not depths(tri, (x, z), (0, 2, 1)).size
        assert len(depths(tri, (x + .004, z), (0, 2, 1))) >= 2


def check_hub(model):
    doc, data = model
    for name in ("S1", "S2", "S3", "S4", "AUX_1", "AUX_2"):
        rear = name.startswith("AUX")
        p = prims(doc, "HUB_" + name + "_SHELL_MESH")[0]
        assert not depths(faces(doc, data, p), (.00011, .00016), (0, 1, 2)).size
        p = prims(doc, "HUB_" + name + "_SOCKET_MESH")[0]
        tri = faces(doc, data, p)
        bore = (.00515 if rear else .00405) - .00017
        centre = depths(tri, (.00011, .00016), (0, 1, 2))
        lip = depths(tri, (bore, .00016), (0, 1, 2))
        sign = -1 if rear else 1
        assert len(centre) and len(lip) and max(lip * sign) - max(centre * sign) > .0004
    for name in ("HUB_REAR_USB_B_SHELL_MESH", "HUB_IEC_INLET_RIM_MESH"):
        metal, floor = prims(doc, name)
        assert not depths(faces(doc, data, metal), (.00017, 0), (0, 1, 2)).size
        assert depths(faces(doc, data, floor), (.00017, 0), (0, 1, 2)).size
    ink = next(i for i, m in enumerate(doc["materials"]) if m["name"] == "R125_HUB_PORT_INK")
    assert len([p for n in ("HUB_LOWER_RECESS_MESH", "HUB_REAR_IO_PANEL_MESH") for p in prims(doc, n) if p["material"] == ink]) == 2


def apertures(models):
    panel, cover = models[ROW_PANEL], models[ROW_COVER]
    wall = wall_faces(panel, {"POLYCARBONATE_OUTER_PANE_MESH", "POLYCARBONATE_INSET_MESH", "LOWER_OPAQUE_INTERFACE_MESH"})
    lid = wall_faces(cover, {"ACCESS_COVER_FACE_MESH", "ACCESS_COVER_EDGE_MESH"})
    for row in "ABCD":
        _, y, z = node(panel[0], f"ROW_{row}_COVER_SEAT_ANCHOR")["translation"]
        for dy, dz in ((.0071, .0083), (-.027, -.031), (.011, -.023)):
            assert not ray_hits(wall, y + dy, z + dz)
            first = ray_hits(lid, dy, dz)[0][1]
            assert first["extras"]["stackerExterior"] and first.get("alphaMode", "OPAQUE") == "OPAQUE"
        if row != "A":
            assert ray_hits(wall, y + .0071, z - .0535)


def verify(base, output):
    ids = sorted({path.relative_to(base).as_posix()[:-4] for folder in ("stacker", "plates", "chute", "windows")
                  for path in (base / "R03" / folder).glob("*.glb")} | CLIP_ASSETS)
    selected = {}
    counts = {}
    for aid in ids:
        before = read_glb(base / (aid + ".glb"))
        after = read_glb(output / (aid + ".glb"))
        old, _ = before
        doc, data = after
        validate_gltf(doc, data)
        if aid not in ("room", "R05/device/flex"):
            assert old["nodes"] == doc["nodes"], aid
        if aid in CLIP_ASSETS:
            counts[aid] = clips(before, after, aid)
        if aid == STACKER:
            check_tower(before, after)
        if aid in (STACKER, SHUTTLE):
            check_shuttle(after)
        if aid == HUB:
            check_hub(after)
        if aid in (ROW_PANEL, ROW_COVER):
            selected[aid] = after
        if aid == CHUTE:
            inner = doc["materials"][prims(doc, "CONTINUOUS_INCLINED_BAFFLE_MESH")[0]["material"]]
            assert inner["extras"]["chuteInterior"] == "powder-coated steel"
        if aid == COVER:
            assert all(doc["materials"][p["material"]]["name"] == "R125_CHUTE_COVER_BLACK" for m in doc["meshes"] for p in m["primitives"])
        if aid.startswith("R03/chute/") or aid.startswith("R03/plates/") or aid in (ROW_PANEL, ROW_COVER, SHUTTLE):
            # Protect mating rails, chute opening and cover slot, plate interfaces,
            # panel perforations, hinge pins, passive-shuttle magnets and guide geometry.
            for n in old["nodes"]:
                name = n.get("name", "")
                if "mesh" not in n or name in CLIP_NAMES:
                    continue
                for a, b in zip(prims(old, name), prims(doc, name), strict=True):
                    assert np.array_equal(faces(*before, a), faces(*after, b)), (aid, name)
    apertures(selected)
    print(f"Checked {len(ids)} shipped assets. Both host scenes retain 12 sets of 4 clips. "
          f"{sum(counts.values())} seated screw heads across standalone and embedded copies. "
          "Four row openings, six circular ports, both keyed inlets, paired shuttle datums and three animation clips passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    verify(args.base, args.output)
