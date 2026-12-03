"""Verify actual row openings and covers from the serialized R12.4 glTF geometry."""

import argparse
import json
from pathlib import Path
import struct

import numpy as np


ASSETS = "R03/windows/"
PANEL = ASSETS + "flex_stacker_right_lower_window"
COVER = ASSETS + "flex_stacker_window_access_cover"


def load(directory, asset):
    raw = (directory / (asset + ".glb")).read_bytes()
    length = struct.unpack_from("<I", raw, 12)[0]
    return json.loads(raw[20:20 + length]), raw[28 + length:]


def read(doc, data, index):
    item = doc["accessors"][index]
    view = doc["bufferViews"][item["bufferView"]]
    dtype = np.dtype({5123: "<u2", 5125: "<u4", 5126: "<f4"}[item["componentType"]])
    width = {"SCALAR": 1, "VEC3": 3}[item["type"]]
    return np.ndarray((item["count"], width), dtype, buffer=data,
                      offset=view.get("byteOffset", 0) + item.get("byteOffset", 0),
                      strides=(view.get("byteStride", width * dtype.itemsize), dtype.itemsize))


def triangles(model, names):
    doc, data = model
    groups = []
    for node in doc["nodes"]:
        if node["name"] in names:
            for p in doc["meshes"][node["mesh"]]["primitives"]:
                idx = read(doc, data, p["indices"]).reshape(-1, 3)
                groups.append((doc["materials"][p["material"]],
                               read(doc, data, p["attributes"]["POSITION"])[idx]))
    return groups


def sorted_faces(groups):
    # Compare oriented triangles geometrically; repartitioning into draw calls is allowed.
    coords = np.ascontiguousarray(np.concatenate([ts for _, ts in groups]).reshape(-1, 9))
    return np.sort(coords.view(np.dtype((np.void, coords.dtype.itemsize * 9))).ravel())


def ray_hits(groups, y, z):
    hits = []
    for mat, tri in groups:
        p0 = tri[:, 0]
        u, v = tri[:, 1] - p0, tri[:, 2] - p0
        det = u[:, 1] * v[:, 2] - u[:, 2] * v[:, 1]
        ok = abs(det) > 1e-13
        divisor = np.where(ok, det, 1)
        a = ((y - p0[:, 1]) * v[:, 2] - (z - p0[:, 2]) * v[:, 1]) / divisor
        b = (u[:, 1] * (z - p0[:, 2]) - u[:, 2] * (y - p0[:, 1])) / divisor
        ok &= (a >= 0) & (b >= 0) & (a + b <= 1)
        x = p0[:, 0] + a * u[:, 0] + b * v[:, 0]
        hits.extend((float(depth), mat) for depth in x[ok])
    return sorted(hits, key=lambda hit: hit[0], reverse=True)


def verify(old, new, cover_roughness=None):
    parts = {
        PANEL: {"POLYCARBONATE_OUTER_PANE_MESH", "POLYCARBONATE_INSET_MESH",
                "LOWER_OPAQUE_INTERFACE_MESH"},
        COVER: {"ACCESS_COVER_FACE_MESH", "ACCESS_COVER_EDGE_MESH"},
    }
    results = {}
    for asset, names in parts.items():
        before = load(old, asset)
        after = load(new, asset)
        assert before[0]["nodes"] == after[0]["nodes"], asset
        old_faces = triangles(before, names)
        used = triangles(after, names)
        assert np.array_equal(sorted_faces(old_faces), sorted_faces(used)), asset
        assert all(m.get("alphaMode", "OPAQUE") == "OPAQUE" and
                   m["pbrMetallicRoughness"]["baseColorFactor"][3] == 1 and
                   not m.get("extras", {}).get("flexViewPane") and
                   "KHR_materials_transmission" not in m.get("extensions", {}) for m, _ in used)
        results[asset] = used

    panel, cover = results[PANEL], results[COVER]
    upper = ray_hits(panel, .2483, -.2877)
    assert upper and upper[0][1]["extras"]["stackerExterior"]
    for row in "ABCD":
        doc = load(new, PANEL)[0]
        seat = next(n["translation"] for n in doc["nodes"] if n["name"] == f"ROW_{row}_COVER_SEAT_ANCHOR")
        # Inside the common transfer path, away from screw axes or triangulation diagonals.
        for dy, dz in ((.0071, .0083), (-.027, -.031), (.011, -.023)):
            assert not ray_hits(panel, seat[1] + dy, seat[2] + dz), row
            hit = ray_hits(cover, dy, dz)[0][1]
            assert hit["extras"]["stackerExterior"]
            roughness = hit["pbrMetallicRoughness"]["roughnessFactor"]
            if cover_roughness is None:
                assert roughness <= .34  # original R12.4 cover
            else:
                assert roughness == cover_roughness
        if row != "A":
            assert ray_hits(panel, seat[1] + .0071, seat[2] - .0535), row
    print("Four through-open routes; four seated covers block the corresponding routes. "
          "The upper wall and inter-row webs are opaque. All oriented triangles and anchor nodes retained.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old_models", type=Path)
    parser.add_argument("new_models", type=Path)
    args = parser.parse_args()
    verify(args.old_models, args.new_models)
