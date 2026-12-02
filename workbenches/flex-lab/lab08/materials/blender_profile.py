"""Use apply() on the native R07 Blender scene to load the same portable map set.

Examples: import via spec_from_file_location, then call apply().
With blender -b previous.blend -P blender_profile.py, apply() executes automatically.
"""
import importlib.util
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("r08_native_finish_definitions", HERE / "surface.py")
surface = importlib.util.module_from_spec(spec)
spec.loader.exec_module(surface)


def load_data_image(name):
    label = "R08_" + name
    img = bpy.data.images.get(label)
    if img is None:
        img = bpy.data.images.load(str(HERE / "maps" / (name + ".png")))
        img.name = label
        img.colorspace_settings.name = "Non-Color"
        img.pack()
    return img


def source_image(socket, route):
    if not socket.is_linked:
        return None
    node = socket.links[0].from_node
    if node.type == "TEX_IMAGE":
        return node
    if node.type in route:
        return source_image(node.inputs[route[node.type]], route)
    return None


def apply():
    patched = []
    for material in bpy.data.materials:
        key = material.get("material_key")
        if (key not in surface.FINISHES and key != "flex_polycarbonate") or not material.use_nodes:
            continue
        shader = next((node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED"), None)
        if shader is None:
            continue
        if key == "flex_polycarbonate":
            for name, value in (("IOR", 1.58), ("Roughness", .027), ("Transmission Weight", 1), ("Coat Weight", 0), ("Metallic", 0)):
                shader.inputs[name].default_value = value
        else:
            name, normal, rough, metal, coat, coat_rough, anisotropy = surface.FINISHES[key]
            roughness = shader.inputs["Roughness"]
            if roughness.is_linked:
                node = source_image(roughness, {"SEPARATE_COLOR": "Color", "MATH": 0})
                if node is None:
                    raise ValueError("Unknown roughness graph in " + material.name)
                node.image = load_data_image(name + "_orm")
            else:
                roughness.default_value = rough
                shader.inputs["Metallic"].default_value = metal
            if normal and shader.inputs["Normal"].is_linked:
                normal_node = shader.inputs["Normal"].links[0].from_node
                if normal_node.type != "NORMAL_MAP":
                    raise ValueError("Unknown normal graph in " + material.name)
                node = source_image(normal_node.inputs["Color"], {})
                if node:
                    node.image = load_data_image(normal + "_normal")
                    normal_node.inputs["Strength"].default_value = .76 if key == "flex_aluminum" else 1
            shader.inputs["Coat Weight"].default_value = coat
            shader.inputs["Coat Roughness"].default_value = coat_rough
            shader.inputs["Anisotropic"].default_value = anisotropy
        material["pbrFinishRevision"] = "R08"
        patched.append(material.name)
    return patched


if __name__ == "__main__":
    print("R08 material instances", apply())
