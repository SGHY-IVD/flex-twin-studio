"""Portable, millimetre-scale powder-coat appearance shared by Flex hardware."""

from copy import deepcopy
from functools import lru_cache
from io import BytesIO
import json
from pathlib import Path

import numpy as np
from PIL import Image

from lab11.wide.geometry import accessor, values
from lab12.hardware_finishes.surface import linear_channel, material_index


# sRGB reference, metal response and perceptual roughness under neutral lighting.
# These are visual estimates. The ORM tile modulates roughness but carries no colour.
REGISTRY = Path(__file__).resolve().parents[4] / "assets/material-archetypes"
CATALOG = json.loads((REGISTRY / "flex-surface-catalog.json").read_text())
PALETTES = json.loads((REGISTRY / "flex-paint-palettes.json").read_text())
PAINT = {t["id"].split(".")[-1]: t for t in CATALOG["tokens"] if t["family"] == "paint"}
BINDINGS = {b["tokenId"]: b["materialName"] for b in CATALOG["bindings"]}
VARIANTS = [p for p in PALETTES["palettes"] if p["id"] != PALETTES["default"]]
TILE_METRES = .016
TEXTURE_NAME = "Flex powder coat • 16 mm"
ALSO_PAINTED = {
    ("FLEX_BODY_MESH", "MAT_FLEX_INTERIOR_LINER_R09"): "black",
    ("LEFT_HINGE_BACKING_STRIP_MESH", "MAT_FLEX_BLACK_COAT_R06"): "black",
    ("RIGHT_HINGE_BACKING_STRIP_MESH", "MAT_FLEX_BLACK_COAT_R06"): "black",
}


@lru_cache(maxsize=1)
def grain_png():
    # Deterministic seamless, isotropic silver/black stipple. A 16 mm tile
    # stays at physical scale when the same part is inspected in an assembly.
    rand = np.random.default_rng(125)
    grain = rand.normal(0, 1, (64, 64))
    low = sum(np.roll(grain, (y, x), (0, 1)) for y in (-1, 0, 1) for x in (-1, 0, 1)) / 3
    rgb = np.full((64, 64, 3), 255, dtype=np.uint8)
    rgb[:, :, 1] = np.clip(np.rint(238 + 7 * grain + 4 * low), 206, 255).astype(np.uint8)
    out = BytesIO()
    Image.fromarray(rgb).save(out, format="PNG")
    return out.getvalue()


def add_grain(doc, data):
    raw = grain_png()
    data.extend(bytes(-len(data) % 4))
    view = len(doc["bufferViews"])
    doc["bufferViews"].append({"buffer": 0, "byteOffset": len(data), "byteLength": len(raw)})
    data.extend(raw)
    images = doc.setdefault("images", [])
    images.append({"name": TEXTURE_NAME, "bufferView": view, "mimeType": "image/png"})
    textures = doc.setdefault("textures", [])
    textures.append({"name": TEXTURE_NAME, "source": len(images) - 1})
    return len(textures) - 1


def paint_kind(part, mat):
    extras = mat.get("extras", {})
    kind = extras.get("r125PaintFamily", extras.get("r124HardwareFinish"))
    if kind in PAINT:
        return kind
    if kind == "deck":
        return "silver"
    return ALSO_PAINTED.get((part, mat.get("name")))


def painted_slot(aid, part):
    """Bind the authored part to an existing mesh-archetype slot, including assemblies."""
    if part.startswith("CADDY_"):
        return "MAT_MODULE_DECK_INTERFACE"
    if aid.startswith("R03/plates/") or part.startswith(("STANDARD_CHASSIS", "STANDARD_CENTER_INSERT",
            "RAISED_RIGHT_STAGING", "STAGING_CENTER_INSERT", "WORK_CENTER_INSERT", "LOWER_CUTOUT_CHASSIS")):
        return "MAT_FIXTURE_DECK_TILE"
    if "GRIPPER" in part or part.startswith("JAW_") or aid.endswith("/flex_gripper"):
        return "MAT_GRIPPER_JAW" if "JAW" in part else "MAT_GRIPPER_BODY"
    if (aid.startswith("R04/pipette/") or "/flex_pipette_" in aid or
            part.startswith(("MAIN_SHELL__", "EJECTOR__", "R11_NARROW_", "UPPER_CAPTIVE_", "LOWER_CAPTIVE_"))):
        return "MAT_PIPETTE_BODY"
    if aid in {"room", "R05/device/flex", "R03/robot/flex_robot_base_deck_rim_r02"}:
        return "MAT_BODY_PAINTED_METAL"
    if aid.startswith(("R03/windows/", "R03/chute/")):
        return "MAT_FIXTURE_BODY"
    return "MAT_MODULE_BODY"


def coated_material(doc, source, kind, tile, channel):
    token = PAINT[kind]
    look = token["appearance"]
    mat = {key: deepcopy(source[key]) for key in ("doubleSided", "occlusionTexture") if key in source}
    mat["name"] = BINDINGS[token["id"]]
    mat["pbrMetallicRoughness"] = {
        "baseColorFactor": linear_rgba(look["color"]),
        "metallicFactor": look["metalness"], "roughnessFactor": look["roughness"],
        "metallicRoughnessTexture": {"index": tile, "texCoord": channel},
    }
    mat["extensions"] = {"KHR_materials_clearcoat": {"clearcoatFactor": look["clearcoat"],
                                               "clearcoatRoughnessFactor": look["clearcoatRoughness"]}}
    # Preserve material metadata consumed by the local reflection renderer.
    mat["extras"] = {**source.get("extras", {}), "r125Paint": kind, "fdt_material_token": token["id"]}
    return material_index(doc, mat)


def linear_rgba(color):
    return [*(linear_channel(c) for c in bytes.fromhex(color[1:])), 1]


def factory_black(doc, binary):
    """Use the same physical UV grain as the printed A1 cover on default black paint."""
    from lab10.enclosure.geometry import append_view
    from lab12.hardware_finishes.black_powder import LOOK, TILE
    materials=[m for m in doc.get('materials',[]) if m.get('name')=='MAT_FLEX_PAINT_BLACK'
               and 'metallicRoughnessTexture' in m.get('pbrMetallicRoughness',{})]
    if not materials:
        return doc,binary
    data=bytearray(binary)
    images=doc.setdefault('images',[])
    textures=doc.setdefault('textures',[])
    textures.append({'source':len(images)})
    images.append({'name':TILE.stem,'mimeType':'image/png','bufferView':append_view(doc,data,TILE.read_bytes())})
    for mat in materials:
        previous=mat['pbrMetallicRoughness']['metallicRoughnessTexture']
        mat['pbrMetallicRoughness']={'baseColorTexture':{**previous,'index':len(textures)-1},
                                     'roughnessFactor':LOOK['roughness'],'metallicFactor':LOOK['metalness']}
        mat.get('extensions',{}).pop('KHR_materials_clearcoat',None)
        if not mat.get('extensions'):
            mat.pop('extensions',None)
    doc['buffers'][0]['byteLength']=len(data)
    return doc,data


def variant_bindings(doc, default):
    factory = doc["materials"][default]
    token_id = factory["extras"]["fdt_material_token"]
    result = []
    for i, palette in enumerate(VARIANTS):
        mat = deepcopy(factory)
        mat["name"] += "_" + palette["id"].upper()
        mat["pbrMetallicRoughness"]["baseColorFactor"] = linear_rgba(palette["colors"][token_id])
        result.append({"material":material_index(doc, mat), "variants":[i]})
    return {"mappings":result}


# These functional tokens carry authored PBR and lettering. They are never
# targeted by the paint palette. Historical slots can migrate on later edits.
PROTECTED = {
    "R125_HOST_PRINT_ATLAS": "print", "R125_HOST_SCREENPRINT": "print",
    "R125_96_ID_INK": "print", "R125_AUX_PANEL_INK": "print",
    "R125_HOST_CONTACT": "contact", "R125_AUX_CONTACT_PLATING": "contact",
    "R125_HOST_SOCKET_POLYMER": "insulator", "R125_AUX_SOCKET_INTERIOR": "insulator",
    "R09_MODULE_SATIN_THERMAL_ALUMINUM": "thermal", "R09_MODULE_BLACK_GASKET": "seal",
}

def apply(doc, binary, asset_id):
    for mat in doc.get("materials", []):
        role = "indicator" if mat.get("extras", {}).get("flexVisualLamp") else PROTECTED.get(mat.get("name"))
        if role:
            mat.setdefault("extras", {})["fdt_material_token"] = "flex.surface." + role
    names = {node["mesh"]: node.get("name", "") for node in doc.get("nodes", []) if "mesh" in node}
    data = bytearray(binary)
    tile = None
    projections = {}
    bindings = {}
    for i, mesh in enumerate(doc.get("meshes", [])):
        for pr in mesh["primitives"]:
            old_index = pr.get("material")
            if old_index is None:
                continue
            source = doc["materials"][old_index]
            kind = paint_kind(names.get(i), source)
            if not kind or "r125Paint" in source.get("extras", {}):
                continue
            if source.get("alphaMode", "OPAQUE") != "OPAQUE":
                raise ValueError(f"{asset_id}: paint assigned to a translucent surface")
            if tile is None:
                tile = add_grain(doc, data)
            attrs = pr["attributes"]
            channel = next(n for n in range(4) if f"TEXCOORD_{n}" not in attrs)
            key = attrs["POSITION"], attrs["NORMAL"]
            if key not in projections:
                # Pick the tangent plane of the dominant normal. Native Flex
                # meshes use metres, so no unwrapping or per-asset UV stretch.
                xyz = values(doc, data, key[0])
                normals = values(doc, data, key[1])
                axis = np.abs(normals).argmax(axis=1)
                plane = np.stack(((axis + 1) % 3, (axis + 2) % 3), axis=1)
                uv = np.take_along_axis(xyz, plane, axis=1) / TILE_METRES
                projections[key] = accessor(doc, data, uv)
            attrs[f"TEXCOORD_{channel}"] = projections[key]
            binding = (old_index, kind, channel)
            if binding not in bindings:
                default = coated_material(doc, source, kind, tile, channel)
                bindings[binding] = (default, variant_bindings(doc, default))
            pr["material"], mappings = bindings[binding]
            pr.setdefault("extras", {})["fdt_material_slot"] = painted_slot(asset_id, names.get(i, ""))
            pr.setdefault("extensions", {})["KHR_materials_variants"] = mappings
    if tile is None:
        return factory_black(doc, binary)
    if "KHR_materials_variants" in doc.get("extensions", {}):
        raise ValueError(f"{asset_id}: merge new palettes with existing variant names before rebuilding")
    doc.setdefault("extensions", {})["KHR_materials_variants"] = {
        "variants": [{"name":v["label"], "extras":{"fdt_palette_id":v["id"]}} for v in VARIANTS]}
    doc.setdefault("extensionsUsed", []).append("KHR_materials_variants")
    doc["buffers"][0]["byteLength"] = len(data)
    return factory_black(doc, data)
