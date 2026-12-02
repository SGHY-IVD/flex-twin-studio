"""Bind fine metal finishes to the authored substrate across the entire GLB catalog."""

from functools import lru_cache
from io import BytesIO

import numpy as np
from PIL import Image


# Perceptual roughness, metallic weight and grain. Tints and inscriptions come
# from the source artwork. The scalar case is also used on UV-less CAD hardware.
PROFILES = {
    "silver-paint": (0.51, 0.14, "coat"),
    "powder-coat": (0.53, 0.035, "coat"),
    "brushed-aluminum": (0.465, 0.93, "brush"),
    "machined-aluminum": (0.485, 0.94, "brush"),
    "thermal-aluminum": (0.50, 0.90, "brush"),
    "brushed-steel": (0.425, 0.94, "brush"),
    "engraving": (0.52, 0.55, "brush"),
    "small-steel": (0.38, 0.83, "brush"),
}
KEYS = {
    "flex_aluminum": "brushed-aluminum",
    "flex_deck": "machined-aluminum",
    "flex_steel": "brushed-steel",
    "lab_stainless": "brushed-steel",
    "lab_hardware": "brushed-steel",
    "flex_light_coat": "powder-coat",
    "mark_engrave": "engraving",
}
NAMES = {
    "R09_MODULE_SILVER_WHITE_COAT": "silver-paint",
    "R09_MODULE_PALE_METAL_CASE": "silver-paint",
    "R11_NARROW_SILVER": "silver-paint",
    "R09_MODULE_BRUSHED_SILVER": "brushed-aluminum",
    "R09_MODULE_SATIN_THERMAL_ALUMINUM": "thermal-aluminum",
    "R09_SATIN_REGISTER_SKIRT": "brushed-aluminum",
    "R09_MODULE_STEEL_OPTICAL_RIM": "small-steel",
    "MAT_FLEX_ENCLOSURE_METAL_R10": "small-steel",
    "MAT_FLEX_96_STEEL_R11": "small-steel",
    "R12_SUPPORT_STEM_SATIN_STEEL": "brushed-steel",
    "R12_CADDY_SOCKET_HEAD_STEEL": "small-steel",
    "R12_CADDY_COUNTERSINK_ALUMINUM": "machined-aluminum",
    "R11_GRIPPER_PIN": "small-steel",
    "R11_GRIPPER_SCREW": "small-steel",
    "R11_GRIPPER_LIP": "small-steel",
    "R11_NARROW_STEEL": "small-steel",
}
GRAIN_NORMALS = {
    "R08_coat_graphite_normal",
    "R08_deck_machined_normal",
    "R09_brushed_stainless_normal",
    "finebrush_normal",
    "R11_NARROW_SATIN_GRAIN",
}


def profile(mat):
    return NAMES.get(mat["name"]) or KEYS.get(mat.get("extras", {}).get("material_key"))


def rgb_linear(hexcode):
    s = np.frombuffer(bytes.fromhex(hexcode.lstrip("#")), dtype=np.uint8) / 255
    return np.where(s <= 0.04045, s / 12.92, ((s + 0.055) / 1.055) ** 2.4)


@lru_cache(maxsize=None)
def tile(grain, channel):
    # Periodic height field for a 24–32 mm authored UV repeat. Subtract a wider
    # Gaussian from the cross-grain spectrum to suppress millimetre-scale blotches.
    size = 128
    noise = np.random.default_rng(12031 if grain == "brush" else 12057).standard_normal(
        (size, size)
    )
    fx = np.fft.rfftfreq(size)[None, :]
    fy = np.fft.fftfreq(size)[:, None]
    u, v = (12.0, 0.56) if grain == "brush" else (0.72, 0.72)
    band = np.exp(-2 * np.pi**2 * ((u * fx) ** 2 + (v * fy) ** 2))
    broad = (
        np.exp(-2 * np.pi**2 * ((20 * fx) ** 2 + (3.1 * fy) ** 2))
        if grain == "brush"
        else np.exp(-2 * np.pi**2 * 3.1**2 * (fx * fx + fy * fy))
    )
    field = np.fft.irfft2(
        np.fft.rfft2(noise) * band * (1 - broad), s=noise.shape, axes=(0, 1)
    )
    field /= field.std()
    if channel == "normal":
        dx = (np.roll(field, 1, 1) - np.roll(field, -1, 1)) * 0.015
        dy = (np.roll(field, -1, 0) - np.roll(field, 1, 0)) * 0.015
        vec = np.stack((dx, dy, np.ones_like(field)), axis=-1)
        pix = 0.5 + 0.5 * vec / np.linalg.norm(vec, axis=-1, keepdims=True)
    else:
        # Metallic weight is uniform. Red is neutral for independent cavity UVs.
        r = 0.95 + np.clip(field, -2.5, 2.5) * (0.010 if grain == "brush" else 0.006)
        pix = np.stack((np.ones_like(field), r, np.ones_like(field)), axis=-1)
    out = BytesIO()
    Image.fromarray(np.uint8(np.rint(np.clip(pix, 0, 1) * 255))).save(
        out, format="PNG", compress_level=9
    )
    return out.getvalue()


def apply(doc, binary, asset_id):
    mats = doc.get("materials", [])
    # A lower and upper face of the Heater-Shaker's single frame had been given
    # different substrate families by R09. Both belong to the same formed sheet.
    if "/flex_heater_shaker_module_" in asset_id:
        for mesh in doc["meshes"]:
            if not mesh.get("name", "").startswith("CADDY_TOP_FRAME_MESH"):
                continue
            deck = next(
                (
                    p["material"]
                    for p in mesh["primitives"]
                    if mats[p["material"]].get("extras", {}).get("material_key")
                    == "flex_deck"
                ),
                None,
            )
            if deck is not None:
                for p in mesh["primitives"]:
                    if mats[p["material"]]["name"] == "R09_MODULE_PALE_METAL_CASE":
                        p["material"] = deck
    users = {p.get("material") for m in doc["meshes"] for p in m["primitives"]}
    buf = bytearray()
    cache = {}
    images = {}

    def source(info):
        return doc["images"][doc["textures"][info["index"]]["source"]].get("name", "")

    def replace_map(info, grain, channel):
        sampler = doc["textures"][info["index"]].get("sampler")
        name = "R12_" + grain + "_" + channel
        if name not in images:
            payload = tile(grain, channel)
            start = len(binary) + len(buf)
            pad = -start % 4
            buf.extend(bytes(pad))
            buf.extend(payload)
            doc["bufferViews"].append(
                {"buffer": 0, "byteOffset": start + pad, "byteLength": len(payload)}
            )
            images[name] = len(doc["images"])
            doc["images"].append(
                {
                    "name": name,
                    "mimeType": "image/png",
                    "bufferView": len(doc["bufferViews"]) - 1,
                }
            )
        key = name, sampler
        if key not in cache:
            cache[key] = len(doc["textures"])
            tex = {"name": name, "source": images[name]}
            if sampler is not None:
                tex["sampler"] = sampler
            doc["textures"].append(tex)
        return {**info, "index": cache[key]}

    for i, mat in enumerate(mats):
        kind = profile(mat)
        extra = mat.get("extras", {})
        if i not in users or not kind or extra.get("r12Surface") == kind:
            continue
        rough, metal, grain = PROFILES[kind]
        pbr = mat["pbrMetallicRoughness"]
        base = pbr.get("baseColorTexture")
        # Only collapse the catalog's plain noise swatches. Screen artwork,
        # baked legends, painted lettering and diagnostic maps stay bound as authored.
        if (
            base
            and source(base) == extra.get("material_key", "") + "_base"
            and "source_srgb" in extra
        ):
            old = pbr.get("baseColorFactor", [1.0, 1.0, 1.0, 1.0])
            pbr["baseColorFactor"] = [
                *np.round(rgb_linear(extra["source_srgb"]) * old[:3], 7).tolist(),
                old[3],
            ]
            del pbr["baseColorTexture"]
        normal = mat.get("normalTexture")
        if normal and source(normal) in GRAIN_NORMALS:
            mat["normalTexture"] = {
                **replace_map(normal, grain, "normal"),
                "scale": 0.32,
            }
        original_orm = pbr.get("metallicRoughnessTexture")
        pbr.update(roughnessFactor=rough, metallicFactor=metal)
        if original_orm:
            pbr["metallicRoughnessTexture"] = replace_map(original_orm, grain, "orm")
            pbr["roughnessFactor"] = round(rough / 0.95, 7)
        ext = mat.get("extensions", {})
        if "KHR_materials_anisotropy" in ext:
            ext["KHR_materials_anisotropy"]["anisotropyStrength"] = 0.18
        if "KHR_materials_clearcoat" in ext and grain == "coat":
            ext["KHR_materials_clearcoat"].update(
                clearcoatFactor=0.045, clearcoatRoughnessFactor=0.50
            )
        mat.setdefault("extras", {})["r12Surface"] = kind
    if buf:
        binary = binary + bytes(buf)
        doc["buffers"][0]["byteLength"] = len(binary)
    return doc, binary
