"""Portable finish bakes and targeted material assignments on the existing export meshes."""
from copy import deepcopy
from .bake import maps
from .well_rims import TYPES as RIM_TYPES, bevel, profile_skirt, emboss_indices

# Preserve the R08 machined deck, front window and coated chamber optics.
FINISH_BY_KEY = {
    "lab_cabinet": "cabinet_enamel", "lab_sage": "cabinet_enamel",
    "lab_hardware": "brushed_stainless", "lab_stainless": "brushed_stainless",
    "flex_steel": "brushed_stainless", "flex_black_polymer": "molded_housing",
    "flex_rubber": "grip_elastomer", "flex_anodized": "anodized_satin",
    "lab_floor": "floor_vinyl", "lab_wall": "wall_eggshell",
    "lab_worktop": "bench_resin", "room_bottle_white": "bottle_polymer",
    "room_bottle_blue": "bottle_polymer", "clip_blue": "molded_housing",
}

# Tones, roughness and faked thin-wall transmission are visual fits, not measurements.
OPTICS = {
    "nest_96_wellplate_200ul_flat": ("clear_flat_well", "FBFCFC", .090, .89, 1.58),
    "corning_384_wellplate_112ul_flat": ("clear_flat_well", "FBFCFC", .090, .89, 1.58),
    "nest_96_wellplate_2ml_deep": ("milky_deep_well", "F5F5EE", .34, .18, 1.49),
    "nest_96_wellplate_100ul_pcr_full_skirt": ("thin_milky_pcr", "F3F4EF", .27, .42, 1.49),
    "opentrons_96_wellplate_200ul_pcr_full_skirt": ("polycarbonate_frame", "FAFBFA", .14, .80, 1.58),
    "nest_1_reservoir_195ml": ("molded_reservoir", "F5F6F2", .225, .60, 1.49),
}


def color(code):
    return [round(((int(code[i:i+2], 16)/255 + .055)/1.055)**2.4, 6) for i in (0,2,4)] + [1]


def positions_by_mesh(doc):
    """Resolve embedded consumables from their semantic roots, independently of node/mesh suffixes."""
    parents = {c:i for i,n in enumerate(doc["nodes"]) for c in n.get("children", [])}
    ownership = {}
    for i,n in enumerate(doc["nodes"]):
        if "mesh" not in n:
            continue
        j = i
        while j is not None:
            key = doc["nodes"][j].get("extras",{}).get("fdt_visual_model_key")
            if key in OPTICS:
                ownership[n["mesh"]] = key
                break
            j = parents.get(j)
    return ownership


def optical(name, tone, roughness, transmission, ior):
    return {"name":name, "pbrMetallicRoughness":{"baseColorFactor":color(tone),
            "metallicFactor":0,"roughnessFactor":roughness}, "doubleSided":False,
            "extensions":{"KHR_materials_transmission":{"transmissionFactor":transmission},
                          "KHR_materials_ior":{"ior":ior}}}


def apply(doc, binary, asset_id):
    material_list = doc.get("materials", [])
    data = bytearray(binary)
    textures = doc.get("textures", [])
    cache = {}
    def tile(info, finish, channel):
        sampler = textures[info["index"]].get("sampler")
        key = (finish,channel,sampler)
        if key not in cache:
            name = "R09_" + finish + "_" + channel
            image = maps(finish)[channel]
            data.extend(bytes(-len(data)%4))
            view = {"buffer":0, "byteOffset":len(data), "byteLength":len(image)}
            data.extend(image)
            doc["bufferViews"].append(view)
            images = doc["images"]
            images.append({"name":name, "mimeType":"image/png", "bufferView":len(doc["bufferViews"])-1})
            tex = {"name":name, "source":len(images)-1}
            if sampler is not None: tex["sampler"] = sampler
            cache[key] = len(textures)
            textures.append(tex)
        return {**info,"index":cache[key]}

    assignments = {p.get("material") for mesh in doc["meshes"] for p in mesh["primitives"]}
    for i,mat in enumerate(material_list):
        key = mat.get("extras",{}).get("material_key")
        finish = FINISH_BY_KEY.get(key)
        # The standalone and embedded Flex inner surfaces are tuned together by the chamber layer.
        if asset_id in {"room","R05/device/flex"} and key in {"flex_black_polymer","flex_anodized"}:
            continue
        if i not in assignments or not finish or "normalTexture" not in mat: continue
        pbr = mat["pbrMetallicRoughness"]
        if "metallicRoughnessTexture" not in pbr: continue
        mat["normalTexture"] = tile(mat["normalTexture"],finish,"normal")
        mat["normalTexture"]["scale"] = 1
        pbr["metallicRoughnessTexture"] = tile(pbr["metallicRoughnessTexture"],finish,"orm")
        pbr.update(roughnessFactor=1,metallicFactor=1)
        if key in {"flex_steel","lab_hardware","lab_stainless"}:
            mat.get("extensions",{}).pop("KHR_materials_clearcoat",None)
        mat.setdefault("extras",{})["r09Finish"] = finish

    owner = positions_by_mesh(doc) if asset_id in {"room","R05/device/flex"} else {}
    variants = {}
    def bind(primitive, tag, replacement):
        # Keep one shared variant per original material/UV binding and visual intent.
        old = primitive["material"]
        if (old,tag) not in variants:
            prior = material_list[old]
            updated = deepcopy(replacement)
            updated["extras"] = {"sourceMaterialKey": prior.get("extras",{}).get("material_key"), "material_key":tag, "r09Finish":tag}
            if "occlusionTexture" in prior:
                updated["occlusionTexture"] = deepcopy(prior["occlusionTexture"])
            variants[old,tag] = len(material_list)
            material_list.append(updated)
        primitive["material"] = variants[old,tag]

    rim_groups = {}
    for i,mesh in enumerate(doc["meshes"]):
        model = owner.get(i,asset_id.rsplit("/",1)[-1])
        if model in RIM_TYPES:
            name = mesh.get("name","").split(".")[0]
            rim_groups.setdefault(model,{})[name] = mesh
        for primitive in mesh["primitives"]:
            if "material" not in primitive: continue
            old = material_list[primitive["material"]]
            key = old.get("extras",{}).get("material_key")
            if model in OPTICS and key in {"well_pp","labware_pp"}:
                tag,tone,rough,transmission,ior = OPTICS[model]
                if tag == "clear_flat_well" and mesh.get("name","").startswith(("WELL_INTERIOR","WELL_OUTER")):
                    tag,tone,rough,transmission = "clear_well_wall","E6E8E8",.12,.60
                if tag=="polycarbonate_frame" and mesh.get("name","").startswith(("WELL_OUTER","WELL_INTERIOR")):
                    tag,tone,rough,transmission,ior = "thin_pp_pcr_well","F6F6F0",.23,.56,1.49
                replacement = optical(old["name"]+"_"+tag,tone,rough,transmission,ior)
                if model in RIM_TYPES:
                    thickness = .00021 if tag == "clear_well_wall" else .00032
                    if mesh.get("name","").startswith("OPEN_PERIMETER_SKIRT"):
                        tag, thickness = "clear_plate_skirt", .00065
                    replacement["extensions"]["KHR_materials_volume"] = {"thicknessFactor":thickness}
                bind(primitive,tag,replacement)
            elif model=="vacuum_hose_routing_example" and "CLEAR_HOSE" in mesh.get("name",""):
                bind(primitive,"clear_flexible_tubing",optical("R09_CLEAR_VACUUM_HOSE","F4F8F7",.16,.90,1.48))
            elif model=="ev_resin_tips_flex_96_labware" and mesh.get("name","").startswith("RESIN_BED"):
                bind(primitive,"diffuse_resin_bed",{"name":"R09_EVOTIP_FILL",
                     "pbrMetallicRoughness":{"baseColorFactor":color("DAD7C5"),"roughnessFactor":.75,"metallicFactor":0}})
            elif asset_id.endswith("/vacuum_waste_carboy"):
                name = mesh.get("name","")
                if name == "TWO_LITRE_GLASS_BOTTLE_MESH":
                    bind(primitive,"borosilicate_body",optical("R09_BOROSILICATE_3_3","FCFDFC",.055,.985,1.47))
                elif name in {"GL80_CAP_CORE_MESH","GL80_CAP_KNURLING_MESH"}:
                    bind(primitive,"blue_gl80_cap",{"name":"R09_GL80_BLUE_PP",
                         "pbrMetallicRoughness":{"baseColorFactor":color("176AB2"),"roughnessFactor":.36,"metallicFactor":0}})
            elif model in {"ev_resin_tips_flex_tall_adapter","ev_resin_tips_flex_short_adapter"} and mesh.get("name")=="LOWER_REGISTER_SKIRT":
                bind(primitive,"satin_register_skirt",{"name":"R09_SATIN_REGISTER_SKIRT",
                    "pbrMetallicRoughness":{"baseColorFactor":color("AEB2B2"),"roughnessFactor":.40,"metallicFactor":.68}})
    for model, parts in rim_groups.items():
        top = parts["PERFORATED_TOP_MESH"]
        bevel(doc,data,model,top,parts["WELL_INTERIORS_MESH"])
        profile_skirt(doc,data,parts["OPEN_PERIMETER_SKIRT_MESH"])
        emboss_indices(doc,data,model,top)
    if len(data)!=len(binary):
        doc["buffers"][0]["byteLength"] = len(data)
    for mat in material_list:
        if not mat.get("extensions"): mat.pop("extensions",None)
        for ext in mat.get("extensions",{}):
            if ext not in doc.setdefault("extensionsUsed",[]): doc["extensionsUsed"].append(ext)
    return doc,bytes(data)
