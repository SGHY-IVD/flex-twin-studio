"""Portable R08 finish layer. Apply after the R07 rack and thin-pane optics profile."""
from copy import deepcopy
from functools import lru_cache
from pathlib import Path

MAPS = Path(__file__).resolve().parent / "maps"
# A missing normal map here reuses a physically related bake, except for axial PP.
FINISHES = {
    "flex_black_coat": ("coat_graphite", "coat_graphite", .39, 0, .10, .39, 0),
    "flex_light_coat": ("coat_light", "coat_graphite", .35, 0, .11, .35, 0),
    "flex_deck": ("deck_machined", "deck_machined", .295, .98, 0, 0, .38),
    "flex_aluminum": ("aluminum_brushed", "deck_machined", .27, .99, 0, 0, .31),
    "lab_worktop": ("bench_resin", "bench_resin", .345, 0, .09, .32, 0),
    "tip_pp": ("tip_pp", None, .255, 0, 0, 0, 0),
}


@lru_cache(maxsize=16)
def png(name):
    return (MAPS / (name + ".png")).read_bytes()


def patch(document, binary, asset_id=""):
    """Update authored materials in place and return (document, embedded_glb_bytes).

    Keep each textureInfo's original UV set, sampler and KHR_texture_transform.
    In the combined Flex asset, different primitives require UV0, UV1 and UV2.
    Preserve separate AO/lightmap bindings and all geometry/scene-tree data.
    """
    textures = document.get("textures", [])
    cache = {}
    for i, tex in enumerate(textures):
        if tex.get("name", "").startswith("R08_"):
            cache[tex["name"], tex.get("sampler")] = i
    buf = None

    def embed(map_key, original):
        nonlocal buf
        name = "R08_" + map_key
        sampler = textures[original["index"]].get("sampler")
        lookup = name, sampler
        if lookup not in cache:
            if buf is None:
                buf = bytearray(binary[:document["buffers"][0]["byteLength"]])
            blob = png(map_key)
            buf.extend(bytes(-len(buf) % 4))
            views = document["bufferViews"]
            view_index = len(views)
            views.append({"buffer": 0, "byteOffset": len(buf), "byteLength": len(blob)})
            buf.extend(blob)
            images = document["images"]
            tex = {"name": name, "source": len(images)}
            images.append({"name": name, "mimeType": "image/png", "bufferView": view_index})
            if sampler is not None:
                tex["sampler"] = sampler
            cache[lookup] = len(textures)
            textures.append(tex)
        info = deepcopy(original)
        info["index"] = cache[lookup]
        return info

    for material in document.get("materials", []):
        extras = material.get("extras", {})
        key = extras.get("material_key")
        if extras.get("pbrFinishRevision") == "R08" or key not in (*FINISHES, "flex_polycarbonate"):
            continue
        if key == "tip_pp" and not material["name"].startswith("MAT_TIP_PP_R07"):
            raise ValueError(f"Apply R07 axial UV optics before R08 finishes: {asset_id}")
        pbr = material.setdefault("pbrMetallicRoughness", {})
        extensions = material.setdefault("extensions", {})
        if key == "flex_polycarbonate":
            material["alphaMode"] = "OPAQUE"
            material["doubleSided"] = False
            pbr.update(metallicFactor=0, roughnessFactor=.027)
            extensions["KHR_materials_transmission"] = {"transmissionFactor": 1}
            extensions["KHR_materials_ior"] = {"ior": 1.58}
            extensions.pop("KHR_materials_clearcoat", None)
            label = "Thin clear polycarbonate"
        else:
            name, normal, rough, metal, coat, coat_rough, anisotropy = FINISHES[key]
            template = pbr.get("metallicRoughnessTexture")
            if template:
                pbr["metallicRoughnessTexture"] = embed(name + "_orm", template)
                # Factors multiply the channels. A zero B channel occupies the dielectric case.
                pbr.update(roughnessFactor=1, metallicFactor=1 if metal else 0)
            else:
                pbr.update(roughnessFactor=rough, metallicFactor=metal)
            if normal and "normalTexture" in material:
                info = embed(normal + "_normal", material["normalTexture"])
                info["scale"] = .76 if key == "flex_aluminum" else 1
                material["normalTexture"] = info
            if coat:
                extensions["KHR_materials_clearcoat"] = {"clearcoatFactor": coat, "clearcoatRoughnessFactor": coat_rough}
            else:
                extensions.pop("KHR_materials_clearcoat", None)
            if anisotropy:
                extensions["KHR_materials_anisotropy"] = {"anisotropyStrength": anisotropy}
            label = name
        if extensions:
            used = document.setdefault("extensionsUsed", [])
            for ext in extensions:
                if ext not in used:
                    used.append(ext)
        else:
            material.pop("extensions", None)
        extras.update(pbrFinishRevision="R08", finishProfile=label)
    if buf is not None:
        document["buffers"][0]["byteLength"] = len(buf)
        binary = bytes(buf)
    if __package__:
        from .cavity import patch as patch_cavity
    else:
        from cavity import patch as patch_cavity
    return patch_cavity(document, binary)
