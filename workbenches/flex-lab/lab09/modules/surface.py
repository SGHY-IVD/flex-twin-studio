"""Embedded glTF material bindings for the R09 Flex module review.

Rules match a module ID and an observed physical part. Mesh topology, transforms,
installation roots, anchors, actions, shared textures and source materials survive.
The three baked maps add indirect contact shading in model space.
"""
from fnmatch import fnmatchcase
from math import sqrt
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
# Display sRGB estimate, metalness, perceptual roughness, existing normal texture source.
# Colors are converted to linear factors for glTF and rendered with the scene's exposure.
FINISHES = {
    "satin_thermal_aluminum": ("D5D5D2", .84, .55, "flex_aluminum"),
    "brushed_silver": ("D7D8D5", .88, .36, "flex_aluminum"),
    "pale_metal_case": ("C7C9C8", .57, .47, "flex_aluminum"),
    "warm_contact_surface": ("585856", .16, .51, "flex_aluminum"),
    "soft_white_coat": ("D8D9D5", .0, .48, "flex_light_coat"),
    "silver_white_coat": ("CFD0CF", .10, .46, "flex_light_coat"),
    "neutral_charcoal": ("373838", .08, .45, "flex_black_polymer"),
    "black_rail": ("292929", .18, .42, "flex_black_polymer"),
    "black_gasket": ("202124", .0, .66, "flex_rubber"),
    "dark_control": ("2B2C2D", .0, .35, "flex_black_polymer"),
    "idle_diffuser": ("C0C4C0", .0, .38, None),
    "ring_magnet": ("AAA9A3", .90, .38, "flex_aluminum"),
    "magnet_bed": ("393B3A", .10, .47, "flex_black_polymer"),
    "graphite_lid": ("414445", .04, .45, "flex_light_coat"),
    "graphite_track": ("4F5151", .47, .44, "flex_aluminum"),
    "neutral_smoke_window": ("D8DBDB", .0, .18, None),
    "brass_fitting": ("BD9E61", .83, .39, "flex_aluminum"),
    "heated_lid_insert": ("984E4F", .02, .60, "flex_rubber"),
    "steel_optical_rim": ("888C8B", .80, .32, "flex_aluminum"),
    "detector_window": ("333735", .0, .22, None),
}
# The strings in each row are masks of mesh node names with the trailing _MESH stripped.
HEATER = {
    "neutral_charcoal": "UPPER_CASE SHAKER_CARRIER CHASSIS_CORE PORT_FASCIA",
    "black_rail": "LATCH_INBOARD_RAIL LATCH_OUTBOARD_RAIL PLATFORM_EDGE_STOP_*",
    "brushed_silver": "LATCH_OUTBOARD_LINK POWER_CONNECTOR_BEZEL",
    "pale_metal_case": "FRONT_CASE_PANEL REAR_CASE_PANEL CADDY_TOP_FRAME",
    "warm_contact_surface": "THERMAL_INTERFACE_PAD",
    "dark_control": "POWER_BUTTON",
    "idle_diffuser": "STATUS_INDICATOR",
    "satin_thermal_aluminum": "CADDY_LIFT_HANDLE CADDY_LOWER_TRAY",
}
TEMPERATURE = {
    "pale_metal_case": "SATIN_SIDE_COVER_* INBOARD_PANEL",
    "graphite_lid": "UPPER_CONTROL_DECK OUTBOARD_VENT_PANEL",
    "satin_thermal_aluminum": "THERMOELECTRIC_SURFACE THERMAL_TRAY_RIM THERMAL_TRAY_END_CLIP",
    "black_gasket": "VENT_SHADOW_BAFFLE",
}
MAGNET = {
    "ring_magnet": "MAGNET_*",
    "magnet_bed": "SPRING_BED_SURFACE PERIMETER_PLATE_SEAT UPPER_CARRIER",
    "pale_metal_case": "LOWER_METAL_HOUSING",
    "black_rail": "*PLATE_GUIDE *COVER_JOINT",
}
CYCLER = {
    "silver_white_coat": "CASE_LEFT_PANEL CASE_RIGHT_PANEL",
    "neutral_charcoal": "FRONT_FASCIA LID_SEAL_CARRIER",
    "soft_white_coat": "LID_CAP LID_LEFT_SKIRT LID_RIGHT_SKIRT",
    "graphite_lid": "CHAMBER_SURROUND LID_FRONT_CHIN LID_INNER_PLATEN",
    "brushed_silver": "LID_SEAL_TRIM",
    "heated_lid_insert": "LID_HEATED_FACE",
    "satin_thermal_aluminum": "THERMAL_BLOCK_96_CAVITIES",
}
STACKER = {
    "silver_white_coat": "HOPPER_OUTER_SIDE_* HOPPER_BACK_PANEL HOPPER_TOP_CAP TOWER_LOWER_SIDE_* TOWER_OUTER_SERVICE_PANEL LOADING_DOOR_FRAME",
    "black_gasket": "VISION_WINDOW_GASKET",
    "graphite_track": "SHUTTLE_ANODIZED_PALLET",
    "neutral_charcoal": "LOADING_DOOR_PULL LED_PORCH POWER_RECESS",
    "neutral_smoke_window": "SMOKED_POLYCARBONATE_WINDOW",
}
HEPA = {
    "graphite_lid": "SERVICE_COVER TOP_FIXED_BEZEL",
    "soft_white_coat": "ENCLOSURE_SIDE_WRAP",
    "dark_control": "FAN_BUTTON UV_LIGHT_BUTTON REAR_POWER_ROCKER",
    "black_gasket": "FOAM_CONTACT_SEAL",
}
READER = {
    "soft_white_coat": "DETECTION_LOWER_HOUSING",
    "silver_white_coat": "LID_DOCK_LANDING",
    "detector_window": "OPTICAL_WINDOW PHOTODIODE_WINDOWS",
    "steel_optical_rim": "PHOTODIODE_RIMS",
}
READER_LID = {
    "graphite_lid": "ILLUMINATION_COVER",
    "neutral_charcoal": "LID_SHOULDER ILLUMINATION_HOUSING",
    "black_gasket": "LID_CAP_SEAM LID_FRONT_GROOVE LID_REAR_GROOVE",
}
VACUUM = {
    "pale_metal_case": "MANIFOLD_SIDE_FENCE_* MANIFOLD_COLLECTOR_FLOOR MANIFOLD_SUMP_OUTER",
    "black_gasket": "MANIFOLD_SEAL",
    "brass_fitting": "MANIFOLD_COUPLER_BRASS",
}
PUMP = {
    "pale_metal_case": "PUMP_CASE",
    "brass_fitting": "PUMP_COUPLER_HEX PUMP_HOSE_NOZZLE",
    "graphite_lid": "PUMP_LID",
    "dark_control": "FRONT_COUPLER_PANEL POWER_PORT_PANEL POWER_ROCKER",
    "black_gasket": "PUMP_FOOT_*",
    "brushed_silver": "CONTROL_BOX_HANDLE",
}
CALIBRATION = {
    "satin_thermal_aluminum": "PROBE_BODY",
    "steel_optical_rim": "PROBE_LANDING_BEZEL",
}
ADAPTER = {"satin_thermal_aluminum": "*"}
TEMP_ADAPTER = {"satin_thermal_aluminum": "MOUNTING_FOOT TUBE_BLOCK_24 PCR_BLOCK_96 CORNER_GUIDES DEEP_PLATE_SADDLES *GUIDE_*"}
ADAPTER_NAMES = ("opentrons_96_deep_well_adapter", "opentrons_96_flat_bottom_adapter",
                 "opentrons_96_pcr_adapter", "opentrons_universal_flat_adapter",
                 "opentrons_universal_flat_adapter_type_b")
RULES = {
    "R03/modules/flex_heater_shaker_module_v1_left": HEATER,
    "R03/modules/flex_heater_shaker_module_v1_right": HEATER,
    "R03/modules/temperature_module_v2_left": TEMPERATURE,
    "R03/modules/temperature_module_v2_right": TEMPERATURE,
    "R03/modules/flex_magnetic_block_v1": MAGNET,
    "R03/modules/flex_thermocycler_module_v2": CYCLER,
    "R03/stacker/flex_stacker_gen1": STACKER,
    "R03/hepa/flex_hepa_uv_module": HEPA,
    "R03/modules/absorbance_reader_v1": READER,
    "R03/modules/opentrons_flex_lid_absorbance_plate_reader_module": READER_LID,
    "R03/vacuum/QC/vacuum_module_v1": VACUUM,
    "R03/vacuum/v10.1.0/vacuum_module_v1": VACUUM,
    "R03/vacuum/common/vacuum_control_box": PUMP,
    "R03/vacuum/common/vacuum_carboy_holder": {"neutral_charcoal": "CRADLE_RETAINING_SLEEVE CRADLE_BOTTLE_SEAT HOLDER_RETAINING_SHELF HOLDER_WALL_DARK_LINER",
                                            "pale_metal_case": "CRADLE_BASE HOLDER_REAR_UPRIGHT"},
    "R04/other/opentrons_calibration_adapter_heatershaker_module": CALIBRATION,
}
for edition in ("QC", "v10.1.0"):
    for size in ("short", "tall"):
        RULES[f"R03/vacuum/{edition}/vacuum_collar_{size}"] = {
            "soft_white_coat": "COLLAR_HOUSING COLLAR_FILTER_SUPPORT_LEDGE",
            "black_gasket": "COLLAR_FILTER_GASKET COLLAR_LOWER_GASKET",
        }
for name in ADAPTER_NAMES:
    RULES["R04/shaker/" + name] = ADAPTER
for name in ("temperature_24_tube_block", "opentrons_aluminum_flat_bottom_plate",
             "opentrons_96_deep_well_temp_mod_adapter", "opentrons_96_well_aluminum_block"):
    RULES["R04/temperature/" + name] = TEMP_ADAPTER


def linear(hex_triplet):
    def channel(s):
        x = int(s, 16) / 255
        return x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4
    return [round(channel(hex_triplet[i:i+2]), 6) for i in (0, 2, 4)] + [1.0]


def read_floats(doc, binary, index):
    a = doc["accessors"][index]
    v = doc["bufferViews"][a["bufferView"]]
    n = {"VEC2": 2, "VEC3": 3}[a["type"]]
    if a["componentType"] != 5126 or v["buffer"] != 0:
        raise ValueError("Module surface expects floating-point source attributes in buffer 0")
    offset = a.get("byteOffset", 0) + v.get("byteOffset", 0)
    stride = v.get("byteStride", n*4)
    return [struct.unpack_from("<"+"f"*n, binary, offset+i*stride) for i in range(a["count"])]


def append_view(doc, binary, data, target=None):
    binary.extend(bytes(-len(binary) % 4))
    view = {"buffer": 0, "byteOffset": len(binary), "byteLength": len(data)}
    if target:
        view["target"] = target
    views = doc["bufferViews"]
    views.append(view)
    binary.extend(data)
    doc["buffers"][0]["byteLength"] = len(binary)
    return len(views)-1


def append_attribute(doc, binary, rows, n):
    values = b"".join(struct.pack("<"+"f"*n, *row) for row in rows)
    view = append_view(doc, binary, values, 34962)
    doc["accessors"].append({"componentType": 5126, "bufferView": view,
                             "type": f"VEC{n}", "count": len(rows)})
    return len(doc["accessors"])-1


def deep_seat_normals(normals):
    # Most of the curved machined surface is represented by the detail normal.
    # Keep the bore walls, underside and a small geometric normal contribution.
    result=[]
    for x,y,z in normals:
        if y <= .12:
            result.append((x,y,z))
            continue
        x,z = .10*x,.10*z
        length = sqrt(1+x*x+z*z)
        result.append((x/length,1/length,z/length))
    return result


def embed_texture(doc, binary, path):
    image = {"bufferView": append_view(doc,binary,path.read_bytes()),
             "mimeType": "image/png", "name": "R09_"+path.stem}
    doc.setdefault("images", []).append(image)
    doc.setdefault("textures", []).append({"source": len(doc["images"])-1})
    return len(doc["textures"])-1


def bind_plate_ao(doc, binary, stem):
    path = HERE / "maps" / (stem + "_ao.png")
    texture_index = embed_texture(doc,binary,path)
    base = next(n for n in doc["nodes"] if n.get("name") == "THERMAL_BASEPLATE_MESH")
    attrs = doc["meshes"][base["mesh"]]["primitives"][0]["attributes"]
    bounds = doc["accessors"][attrs["POSITION"]]
    x0, _, z0 = bounds["min"]
    x1, _, z1 = bounds["max"]
    return texture_index, (x0,x1,z0,z1)


def plate_uv(positions, normals, bounds):
    x0,x1,z0,z1 = bounds
    # Baked with a white four-pixel border. The lower face samples that border.
    return [((4+(p[0]-x0)/(x1-x0)*328)/336, (4+(p[2]-z0)/(z1-z0)*224)/232)
            if n[1] > -.2 else (.004,.004) for p,n in zip(positions,normals)]


def add_finish(doc, role, normal, ao=None):
    color, metal, rough, _ = FINISHES[role]
    mat = {"name": "R09_MODULE_"+role.upper(),
           "pbrMetallicRoughness": {"baseColorFactor": linear(color),
                                    "metallicFactor": metal, "roughnessFactor": rough},
           "extras": {"fdt_surface_revision": "R09", "fdt_module_finish": role}}
    if normal:
        mat["normalTexture"] = dict(normal, scale=.16 if metal >= .4 else .27)
    if ao:
        mat["occlusionTexture"] = {"index": ao[0], "texCoord": ao[1], "strength": .68}
    if role == "neutral_smoke_window":
        # The existing solid frame surrounds the actual pane. Standard glTF
        # transmission gives an open optical path when labware is behind it.
        mat["extensions"] = {"KHR_materials_transmission": {"transmissionFactor": .89},
                             "KHR_materials_ior": {"ior": 1.58}}
        for key in mat["extensions"]:
            used = doc.setdefault("extensionsUsed", [])
            if key not in used:
                used.append(key)
    doc["materials"].append(mat)
    return len(doc["materials"])-1


def apply(doc, binary, asset_id):
    rules = RULES.get(asset_id)
    if not rules or any(m.get("extras", {}).get("fdt_module_finish") for m in doc["materials"]):
        return doc, binary
    # The previously assembled room has no embedded meshes for these detachable modules.
    roles = [(role, selector) for role, patterns in rules.items() for selector in patterns.split()]
    maps = {m.get("extras", {}).get("material_key"): m["normalTexture"] for m in doc["materials"]
            if "normalTexture" in m}
    stem = asset_id.split("/")[-1]
    buf = bytearray(binary)
    ao_data = bind_plate_ao(doc, buf, stem) if asset_id in {"R04/shaker/"+s for s in ADAPTER_NAMES[:3]} else None
    contact_tex = (embed_texture(doc,buf,HERE/"maps"/"deep_contact_normal.png")
                   if stem == "opentrons_96_deep_well_adapter" else None)
    cache = {}
    for node in doc["nodes"]:
        if "mesh" not in node:
            continue
        name = node.get("name","").removesuffix("_MESH")
        role = next((r for r, pat in roles if fnmatchcase(name, pat)), None)
        if not role:
            continue
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            attrs = prim["attributes"]
            old = doc["materials"][prim["material"]]
            if old.get("extras", {}).get("fdt_module_finish") or old.get("name","").startswith("MAT_DEBUG"):
                continue
            if old.get("extras",{}).get("material_key") in ("adhesive_label","ink"):
                continue
            has_uv = "TEXCOORD_0" in attrs
            ao = None
            contact = name == "NESTING_CONTACT_CONTOURS" and contact_tex is not None
            if ao_data:
                tex, bound = ao_data
                pos = read_floats(doc, buf, attrs["POSITION"])
                nor = read_floats(doc, buf, attrs["NORMAL"])
                uv = 1
                while f"TEXCOORD_{uv}" in attrs:
                    uv += 1
                attrs[f"TEXCOORD_{uv}"] = append_attribute(doc, buf, plate_uv(pos,nor,bound), 2)
                ao = tex,uv
                if contact:
                    attrs["NORMAL"] = append_attribute(doc,buf,deep_seat_normals(nor),3)
            key = role, has_uv, ao, contact
            if key not in cache:
                normal = maps.get(FINISHES[role][3]) if has_uv else None
                cache[key] = add_finish(doc, role, normal, ao)
                if contact:
                    doc["materials"][cache[key]]["normalTexture"] = {"index":contact_tex,"texCoord":ao[1],"scale":1.0}
            prim["material"] = cache[key]
    return doc, bytes(buf)
