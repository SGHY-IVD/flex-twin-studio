"""Remove the separate R06 fascia glyphs and light the existing LCD pixels."""

from copy import deepcopy

HOSTS = {"room", "R05/device/flex", "R03/robot/flex_robot_base_deck_rim_r02"}
OLD_GLYPHS = {"R06_BROW_FLEX", "R06_BROW_OPENTRONS"}
INK = "MAT_FLEX_ENCLOSURE_INK_R10"
DISPLAY = "MAT_FLEX_DISPLAY_PIXELS_R12"


def remove_old_glyphs(doc):
    # The R08 room has two separate lettering meshes. Keep node indices stable
    # for installed-device animation targets, saved selections and datum paths.
    nodes = doc["nodes"]
    retired = {
        node["mesh"]
        for node in nodes
        if node.get("name") in OLD_GLYPHS and "mesh" in node
    }
    if not retired:
        return
    if any(
        node.get("mesh") in retired and node.get("name") not in OLD_GLYPHS
        for node in nodes
    ):
        raise ValueError("R06 brow geometry is shared with a different part")
    keep = [i for i in range(len(doc["meshes"])) if i not in retired]
    new_index = {old: new for new, old in enumerate(keep)}
    doc["meshes"] = [doc["meshes"][i] for i in keep]
    for node in nodes:
        if "mesh" in node:
            old = node.pop("mesh")
            if old not in retired:
                node["mesh"] = new_index[old]


def apply(doc, binary, asset_id):
    if asset_id not in HOSTS:
        return doc, binary
    body = next(n for n in doc["nodes"] if n.get("name") == "FLEX_BODY_MESH")
    mesh = doc["meshes"][body["mesh"]]
    materials = doc["materials"]
    body_materials = [(p, materials[p["material"]]) for p in mesh["primitives"]]
    if not any(m["name"] == INK for _, m in body_materials):
        raise ValueError("The R10 fascia wordmark is missing")
    displays = [(p, m) for p, m in body_materials if m["name"] in {"UI", DISPLAY}]
    if len(displays) != 1:
        raise ValueError("Expected one textured display on the Flex chassis")
    primitive, material = displays[0]
    if material["name"] != DISPLAY:
        display = deepcopy(material)
        display["name"] = DISPLAY
        pbr = display["pbrMetallicRoughness"]
        # Split diffuse and backlit response. Black text and the existing
        # color progression come from the same sRGB image for both lobes.
        pbr["baseColorFactor"] = [0.70, 0.70, 0.70, 1.0]
        display["emissiveTexture"] = deepcopy(pbr["baseColorTexture"])
        display["emissiveFactor"] = [0.30, 0.30, 0.30]
        primitive["material"] = len(materials)
        materials.append(display)
    remove_old_glyphs(doc)
    return doc, binary
