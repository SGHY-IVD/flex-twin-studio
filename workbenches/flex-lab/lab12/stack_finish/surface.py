"""Bind the Stacker replacement wall and row covers to opaque paint in native glTF."""

from copy import deepcopy

import numpy as np

from lab10.enclosure.geometry import accessor, read
from lab12.hardware_finishes.surface import coating


PANEL = "R03/windows/flex_stacker_right_lower_window"
COVER = "R03/windows/flex_stacker_window_access_cover"
PARTS = {
    PANEL: ("silver", {"LOWER_OPAQUE_INTERFACE_MESH", "POLYCARBONATE_INSET_MESH",
                       "POLYCARBONATE_OUTER_PANE_MESH"}),
    COVER: ("black", {"ACCESS_COVER_FACE_MESH", "ACCESS_COVER_EDGE_MESH"}),
}


def paint_pair(doc, kind):
    inside = coating(doc, kind)
    outside = deepcopy(doc["materials"][inside])
    outside["name"] += "_STACKER_EXTERIOR"
    outside.setdefault("extras", {})["stackerExterior"] = True
    if kind == "black":
        # The removable stamped cover catches a narrower highlight than the chassis.
        outside["pbrMetallicRoughness"]["roughnessFactor"] = .30
    doc["materials"].append(outside)
    return inside, len(doc["materials"]) - 1


def bind_sheet(doc, data, mesh, inside, outside):
    # Each CAD part has one original vertex stream. R12.1 split only the indices to
    # shade the faces and edges differently. Reuse every vertex and the original cuts.
    primitives = mesh["primitives"]
    template = {k: v for k, v in primitives[0].items() if k not in ("indices", "material")}
    if any({k: v for k, v in p.items() if k not in ("indices", "material")} != template
           for p in primitives):
        raise ValueError("Expected shared vertex attributes on the Stacker sheet")
    ids = np.concatenate([read(doc, data, p["indices"]).reshape(-1, 3) for p in primitives])
    xyz = read(doc, data, template["attributes"]["POSITION"])[ids]
    normals = np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0])
    # +X is the outward normal in both native assets. Include bevels tipped outward.
    exterior = normals[:, 0] > .25 * np.linalg.norm(normals, axis=1)
    outputs = []
    for mask, material in ((exterior, outside), (~exterior, inside)):
        if np.any(mask):
            outputs.append({**template, "material": material,
                            "indices": accessor(doc, data, ids[mask].ravel(), indices=True)})
    mesh["primitives"] = outputs


def apply(doc, binary, asset_id):
    if asset_id not in PARTS:
        return doc, binary
    kind, expected = PARTS[asset_id]
    targets = {n["name"]: n["mesh"] for n in doc["nodes"] if n.get("name") in expected}
    if targets.keys() != expected:
        raise ValueError(f"Missing Stacker sheet geometry in {asset_id}: {expected - targets.keys()}")
    if all(any(doc["materials"][p["material"]].get("extras", {}).get("stackerExterior")
               for p in doc["meshes"][i]["primitives"]) for i in targets.values()):
        return doc, binary

    data = bytearray(binary)
    inside, outside = paint_pair(doc, kind)
    for i in targets.values():
        bind_sheet(doc, data, doc["meshes"][i], inside, outside)
    doc["buffers"][0]["byteLength"] = len(data)
    return doc, bytes(data)
