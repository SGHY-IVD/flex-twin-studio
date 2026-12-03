"""Seat the measured, low-poly bottom frame under existing Flex deck fixtures."""
from pathlib import Path

import numpy as np

from lab10.enclosure.geometry import accessor, read
from lab12.hardware_finishes.surface import coating

ASSETS = {"room", "R03/robot/flex_robot_base_deck_rim_r02", "R05/device/flex"}
FRAME = "R124_DECK_UNDERFRAME"
COVER = "R124_A1_EXPANSION_COVER"
HERE = Path(__file__).resolve().parent


def fit_exhaust(doc, binary):
    """Drop only the terminal duct run below the untouched STEP rear crossbeam."""
    name = "CADDY_REAR_EXHAUST_DUCT_MESH"
    node = next(n for n in doc["nodes"] if n.get("name") == name)
    if node.get("extras", {}).get("r124RearBraceClearance"):
        return doc, binary
    data = bytearray(binary)
    for prim in doc["meshes"][node["mesh"]]["primitives"]:
        attrs = prim["attributes"]
        xyz = read(doc, data, attrs["POSITION"])
        normals = read(doc, data, attrs["NORMAL"])
        z = xyz[:, 2] + node["translation"][2]
        # The duct remains attached at its original inlet; the part has no
        # mating anchor beyond it. Below the rear brace the channel straightens.
        phase = np.clip((-.259 - z) / .048, 0., 1.)
        xyz[:, 1] -= .023 * phase
        slope = np.where((phase > 0.) & (phase < 1.), .023 / .048, 0.)
        normals[:, 2] -= normals[:, 1] * slope
        normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-8)
        attrs["POSITION"] = accessor(doc, data, xyz)
        attrs["NORMAL"] = accessor(doc, data, normals)
    node.setdefault("extras", {})["r124RearBraceClearance"] = True
    doc["buffers"][0]["byteLength"] = len(data)
    return doc, bytes(data)


def apply(doc, binary, asset_id):
    if asset_id == "R03/modules/flex_thermocycler_module_v2":
        return fit_exhaust(doc, binary)
    if asset_id not in ASSETS:
        return doc, binary
    bodies = [n for n in doc["nodes"] if n.get("name") == "FLEX_BODY_MESH"]
    if len(bodies) != 1:
        raise ValueError("Could not identify the deck frame in " + asset_id)
    if any(n.get("name") == FRAME for n in doc["nodes"]):
        return doc, binary

    data = bytearray(binary)
    black = coating(doc, "black")
    with np.load(HERE / "deck-frame.npz", allow_pickle=False) as cache:
        for name, parts, tags in [
            (FRAME, ["frame"], {"role": "fixed-deck-support", "fixturePlaneMM": -6.2}),
            (COVER, ["cover", "screws"], {"role": "removable-thermocycler-expansion-cover",
                                          "slot": "A1", "rearOfSlot": True}),
        ]:
            # Each functionally independent piece uses one material and one draw.
            verts = []
            indices = []
            count = 0
            for part in parts:
                v = cache[part + "_vertices"]
                verts.append(v)
                indices.append(cache[part + "_indices"].astype("int32") + count)
                count += len(v)
            values = np.vstack(verts)
            mesh = {"name": name, "primitives": [{
                "attributes": {"POSITION": accessor(doc, data, values[:, :3]),
                               "NORMAL": accessor(doc, data, values[:, 3:])},
                "indices": accessor(doc, data, np.concatenate(indices), indices=True), "material": black,
            }]}
            bodies[0].setdefault("children", []).append(len(doc["nodes"]))
            doc["nodes"].append({"name": name, "mesh": len(doc["meshes"]), "extras": tags})
            doc["meshes"].append(mesh)
    doc["buffers"][0]["byteLength"] = len(data)
    return doc, bytes(data)
