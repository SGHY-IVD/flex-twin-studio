"""Assign hardware finishes by physical face, retaining original graphics and moving parts."""

from copy import deepcopy
import re


# Colors are sRGB display targets. glTF stores linear reflectance factors.
# The caddy-flange stock and the removable deck surface share one finish.
FINISHES = {
    "silver": ("C3C5C5", .27, .40),
    "black": ("343638", .17, .34),
    "deck": ("C7C8C7", .93, .35),
    "handle": ("C9CACA", .92, .29),
}
PREFIX = "R124_HARDWARE_"
CADDY_RIMS = {
    "CADDY_TOP_FRAME_MESH", "CADDY_DECK_FRAME_MESH", "CADDY_U_FRAME_MESH", "CADDY_SPAN_MESH",
    "CADDY_DECK_COUNTERSINKS_R12",
}
CADDY_TRAYS = {"CADDY_LOWER_TRAY_MESH", "CADDY_BASE_TRAY_MESH"}
DECK_BODY = {
    "STANDARD_CHASSIS_MESH", "STANDARD_CENTER_INSERT_MESH",
    "LOWER_CUTOUT_CHASSIS_MESH", "RAISED_RIGHT_STAGING_CHASSIS_MESH",
    "STAGING_CENTER_INSERT_MESH", "WORK_CENTER_INSERT_MESH",
}
# Original part/material pairs distinguish an enclosure from its connectors,
# optical windows, magnets, heat-transfer faces and handle grip pads.
SILVER_FACES = {
    "R09_MODULE_PALE_METAL_CASE": {
        "FRONT_CASE_PANEL_MESH", "REAR_CASE_PANEL_MESH", "INBOARD_PANEL_MESH",
        "SATIN_SIDE_COVER_01_MESH", "SATIN_SIDE_COVER_02_MESH",
        "LOWER_METAL_HOUSING_MESH", "PUMP_CASE_MESH",
    },
    "R09_MODULE_SILVER_WHITE_COAT": {
        "CASE_LEFT_PANEL_MESH", "CASE_RIGHT_PANEL_MESH", "LID_DOCK_LANDING_MESH",
        "HOPPER_BACK_PANEL_MESH", "HOPPER_OUTER_SIDE_1_MESH", "HOPPER_OUTER_SIDE_2_MESH",
        "HOPPER_TOP_CAP_MESH", "LOADING_DOOR_FRAME_MESH", "TOWER_LOWER_SIDE_1_MESH",
        "TOWER_LOWER_SIDE_2_MESH", "TOWER_OUTER_SERVICE_PANEL_MESH",
    },
    "R09_MODULE_SOFT_WHITE_COAT": {"DETECTION_LOWER_HOUSING_MESH", "ENCLOSURE_SIDE_WRAP_MESH"},
    "R09_MODULE_GRAPHITE_LID": {"ILLUMINATION_COVER_MESH", "SERVICE_COVER_MESH"},
    "MAT_FLEX_LIGHT_COAT_R06": {
        "FLEX_BODY_MESH", "CARRIAGE_X_MESH", "GANTRY_Y_MESH", "GRIPPER_FLEX_MESH",
        "JAW_NEG_Y_MESH", "JAW_POS_Y_MESH", "MAIN_SHELL__CURVED_CORNERS",
        "EJECTOR__SILVER_FASCIA", "LOWER_CAPTIVE_RAIL_RETAINER", "UPPER_CAPTIVE_RAIL_RETAINER",
        "TOWER_INBOARD_LOWER_BULKHEAD_MESH", "HUB_MAIN_SHELL_MESH",
    },
}
BLACK_FACES = {
    "R09_MODULE_NEUTRAL_CHARCOAL": {
        "FRONT_FASCIA_MESH", "PORT_FASCIA_MESH", "UPPER_CASE_MESH",
        "ILLUMINATION_HOUSING_MESH", "LID_SHOULDER_MESH",
    },
    "R09_MODULE_GRAPHITE_LID": {
        "OUTBOARD_VENT_PANEL_MESH", "UPPER_CONTROL_DECK_MESH", "PUMP_LID_MESH",
        "TOP_FIXED_BEZEL_MESH",
    },
    "MAT_FLEX_BLACK_COAT_R06": {
        "FLEX_BODY_MESH", "GRIPPER_FLEX_MESH", "JAW_POS_Y_MESH", "JAW_NEG_Y_MESH",
        "CARRIAGE_X_MESH", "CARRIAGE_X_LEFT_MOUNT_MESH", "CARRIAGE_X_RIGHT_MOUNT_MESH",
        "R12_FRONT_DOOR_PULL", "R12_MIDDLE_HINGE_LOWER_LEAVES",
        "R12_MIDDLE_HINGE_UPPER_LEAVES_AND_PINS", "R12_ROOF_HINGE_MOVING_LEAVES",
    },
    "MAT_FLEX_96_CHARCOAL_R11": {"MAIN_SHELL__CURVED_CORNERS", "EJECTOR__SILVER_FASCIA"},
}
MODULE_FAMILIES = {
    "R03/modules/flex_heater_shaker_module_v1_left", "R03/modules/flex_heater_shaker_module_v1_right",
    "R03/modules/temperature_module_v2_left", "R03/modules/temperature_module_v2_right",
    "R03/modules/flex_thermocycler_module_v2", "R03/modules/absorbance_reader_v1",
}
SOURCE_SWATCHES = {"flex_black_coat_base", "flex_light_coat_base", "flex_black_polymer_base"}


def linear_channel(byte):
    s = byte / 255
    return round(s / 12.92 if s <= .04045 else ((s + .055) / 1.055) ** 2.4, 7)


def material_index(doc, mat):
    materials = doc.setdefault("materials", [])
    for idx, current in enumerate(materials):
        if current == mat:
            return idx
    for key in mat.get("extensions", {}):
        used = doc.setdefault("extensionsUsed", [])
        if key not in used:
            used.append(key)
    materials.append(mat)
    return len(materials) - 1


def finish(kind):
    code, metal, rough = FINISHES[kind]
    mat = {
        "name": PREFIX + kind.upper(),
        "pbrMetallicRoughness": {
            "baseColorFactor": [*(linear_channel(c) for c in bytes.fromhex(code)), 1],
            "metallicFactor": metal,
            "roughnessFactor": rough,
        },
        "extras": {"r124HardwareFinish": kind},
    }
    if kind in {"black", "silver"}:
        mat["extensions"] = {"KHR_materials_clearcoat": {
            "clearcoatFactor": .09, "clearcoatRoughnessFactor": .43,
        }}
    return mat


def coating(doc, kind):
    """A UV-independent opaque surface for new hardware, deduplicated within this GLB."""
    return material_index(doc, finish(kind))


def finish_for(part, name, aid):
    if aid in MODULE_FAMILIES:
        if part in CADDY_RIMS:
            return "deck"
        if part in CADDY_TRAYS:
            return "silver"
        if part.startswith("CADDY_") and ("LIFT_HANDLE" in part or part == "CADDY_HANDLE_MESH"):
            return "handle"
    if name == "MAT_FLEX_DECK_R06" and (part in DECK_BODY or aid.startswith("R03/plates/")):
        return "deck"
    if name in {"R11_NARROW_SILVER", "R11_NARROW_GRAPHITE"}:
        return "silver" if name.endswith("SILVER") else "black"
    if part in SILVER_FACES.get(name, ()):
        return "silver"
    if part in BLACK_FACES.get(name, ()):
        return "black"
    return None


def texture_name(doc, info):
    return doc["images"][doc["textures"][info["index"]]["source"]].get("name", "")


def split_hepa_wrap(doc, binary):
    # The official HEPA front (buttons) is silver; the short side returns
    # are graphite. The original single wrap primitive covers all four faces.
    from lab11.wide.geometry import accessor, values

    node = next(n for n in doc["nodes"] if n.get("name") == "ENCLOSURE_SIDE_WRAP_MESH")
    mesh = doc["meshes"][node["mesh"]]
    if len(mesh["primitives"]) != 1:
        return doc, binary
    original = mesh["primitives"][0]
    triangles = values(doc, binary, original["indices"]).reshape(-1, 3)
    points = values(doc, binary, original["attributes"]["POSITION"])
    centers = points[triangles].mean(axis=1)
    # Classify the folded sheet at its corner bisectors, including its cut edges.
    to_side = abs(points[:, 0]).max() - abs(centers[:, 0])
    to_front_or_back = abs(points[:, 2]).max() - abs(centers[:, 2])
    side = to_side < to_front_or_back
    if not side.any() or side.all():
        raise ValueError("HEPA side returns cannot be separated from the front fascia")
    data = bytearray(binary)
    dark = finish("black")
    dark["doubleSided"] = doc["materials"][original["material"]].get("doubleSided", False)
    mesh["primitives"] = [
        {**original, "indices": accessor(doc, data, triangles[~side].ravel(), indices=True)},
        {**original, "indices": accessor(doc, data, triangles[side].ravel(), indices=True),
         "material": material_index(doc, dark)},
    ]
    doc["buffers"][0]["byteLength"] = len(data)
    return doc, bytes(data)


def apply(doc, binary, asset_id):
    if asset_id.startswith("R03/windows/"):
        return doc, binary
    if asset_id == "R03/hepa/flex_hepa_uv_module":
        doc, binary = split_hepa_wrap(doc, binary)
    norm = {}
    for i, tex in enumerate(doc.get("textures", [])):
        name = doc["images"][tex["source"]].get("name", "")
        if name in {"R12_brush_normal", "R12_coat_normal"}:
            norm.setdefault(name, i)

    # Nodes have semantic part names; mesh names may only carry a generic CAD name.
    memo = {}
    for node in doc.get("nodes", []):
        if "mesh" not in node:
            continue
        part = re.sub(r"\.\d+$", "", node.get("name", ""))
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            original = prim.get("material")
            if original is None:
                continue
            source = doc["materials"][original]
            kind = finish_for(part, source["name"], asset_id)
            if not kind or source.get("alphaMode", "OPAQUE") != "OPAQUE":
                continue
            base = source.get("pbrMetallicRoughness", {}).get("baseColorTexture")
            if base and texture_name(doc, base) not in SOURCE_SWATCHES:
                # Label atlases, UV-registered graphics and baked markings are independent.
                continue
            # Retain the source's grain UV and only bind a fine tile when the attribute exists.
            normal = source.get("normalTexture", {})
            uv = normal.get("texCoord", 0)
            fine = norm.get("R12_brush_normal" if kind in {"deck", "handle"} else "R12_coat_normal")
            if f"TEXCOORD_{uv}" not in prim["attributes"]:
                fine = None
            key = original, kind, fine, uv
            if key not in memo:
                mat = finish(kind)
                for slot in ("doubleSided", "occlusionTexture"):
                    if slot in source:
                        mat[slot] = deepcopy(source[slot])
                if fine is not None:
                    mat["normalTexture"] = {"index": fine, "texCoord": uv, "scale": .24}
                memo[key] = material_index(doc, mat)
            prim["material"] = memo[key]
    return doc, binary
