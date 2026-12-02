"""Physically locate reusable lamp materials on the released R09 meshes."""
import json
import re
from pathlib import Path

PROFILES = json.loads(Path(__file__).with_name("profiles.json").read_text())

HOSTS = {"room", "R05/device/flex", "R03/robot/flex_robot_base_deck_rim_r02"}
MODULE = "R03/modules/"
TARGETS = {
    MODULE + "flex_heater_shaker_module_v1_left": ("heater", {"STATUS_INDICATOR_MESH": "status"}),
    MODULE + "flex_heater_shaker_module_v1_right": ("heater", {"STATUS_INDICATOR_MESH": "status"}),
    MODULE + "flex_thermocycler_module_v2": ("cycler", {"FRONT_STATUS_DIFFUSER_MESH": "status"}),
    MODULE + "temperature_module_v2_left": ("temperature", {"THERMAL_STATUS_STRIP_MESH": "status"}),
    MODULE + "temperature_module_v2_right": ("temperature", {"THERMAL_STATUS_STRIP_MESH": "status"}),
    MODULE + "opentrons_flex_lid_absorbance_plate_reader_module":
        ("reader", {"ILLUMINATION_STATUS_LIGHT_MESH": "status"}),
    "R03/stacker/flex_stacker_gen1": ("stacker", {"STATUS_LIGHT_MESH": "status"}),
    "R03/vacuum/common/vacuum_control_box": ("vacuum", {"PUMP_LED_DIFFUSER_MESH": "status"}),
    "R03/hepa/flex_hepa_uv_module": ("hepa", {"FAN_BUTTON_LIGHT_RING_MESH": "fan",
                                              "UV_LIGHT_BUTTON_LIGHT_RING_MESH": "uv"}),
}


def material(kind, channel):
    tube = channel == "tube"
    # A glossy dielectric interface over the diffuse emitter represents the
    # cover and its moving reflection without a second coplanar surface.
    ext = {"KHR_materials_clearcoat": {"clearcoatFactor": .86, "clearcoatRoughnessFactor": .14},
           "KHR_materials_ior": {"ior": 1.48}}
    if tube:
        ext.update({"KHR_materials_transmission": {"transmissionFactor": .72},
                    "KHR_materials_volume": {"thicknessFactor": .0012}})
    dark = tube
    lamp = {"schemaVersion": 1, "kind": kind, "channel": channel, "default": "off" if tube else "idle",
            "stateFormat": ["sRGB", "optional wave", "optional alternate sRGB"],
            "states": {"off": ["#000000"], "on": ["#acdcdf"]} if tube else PROFILES[kind]}
    if kind == "hepa" and channel in ("uv", "tube"):
        lamp["uvRequires"] = ["mountedOnRoof", "frontDoorClosed", "powerOn", "serviceComplete", "hostNotRunning"]
    if tube:
        lamp["visibleEmissionScale"] = .2
    return {
        "name": f"R10_{kind.upper()}_{channel.upper()}_LENS",
        "pbrMetallicRoughness": {"baseColorFactor": [.85,.90,.91,1] if tube else [.10,.12,.13,1],
                                 "roughnessFactor": .18 if tube else .37, "metallicFactor": 0},
        "emissiveFactor": [0,0,0] if dark else [.88,.94,1],
        "extensions": ext,
        "extras": {"flexVisualLamp": lamp,
                   "optics": "UV-transparent tube envelope" if tube else "diffuser with glossy dielectric cover"}
    }


def apply(doc, binary, asset_id):
    if asset_id in HOSTS:
        kind, targets = "robot", {"FLEX_BODY_MESH": "status"}
    elif asset_id in TARGETS:
        kind, targets = TARGETS[asset_id]
    else:
        return doc, binary
    cache = {}
    for node in doc["nodes"]:
        name = node.get("name", "")
        channel = targets.get(name)
        if kind == "hepa" and re.fullmatch(r"(FRONT|REAR)_GLASS_TUBE_[12]_MESH", name):
            channel = "tube"
        if not channel or "mesh" not in node:
            continue
        for primitive in doc["meshes"][node["mesh"]]["primitives"]:
            old = doc["materials"][primitive["material"]]
            if old.get("extras", {}).get("flexVisualLamp"):
                continue
            if kind == "robot" and old.get("extras", {}).get("material_key") != "flex_led":
                continue
            if channel not in cache:
                lens = material(kind, channel)
                used = doc.setdefault("extensionsUsed", [])
                used.extend(k for k in lens["extensions"] if k not in used)
                cache[channel] = len(doc["materials"])
                doc["materials"].append(lens)
            primitive["material"] = cache[channel]
    return doc, binary
