import argparse
import json
import math
import os
import re
import sys

import bpy
from mathutils import Vector


MM_TO_M = 0.001


def parse_args():
    parser = argparse.ArgumentParser(
        description="Generate a Blender labware source template from an official Opentrons labware definition."
    )
    parser.add_argument("--definition", required=True, help="Path to an official labware definition JSON file.")
    parser.add_argument("--out", required=True, help="Path to the output .blend file.")
    parser.add_argument(
        "--max-well-anchors",
        type=int,
        default=384,
        help="Maximum number of well anchor empties to create. Default: 384.",
    )
    parser.add_argument(
        "--material-archetypes",
        required=False,
        help="Path to project-owned material archetype JSON. Materials are visual/interaction projection data, not official Opentrons facts.",
    )
    parser.add_argument("--template-version", default="1", help="Project template schema version written to the root empty.")
    parser.add_argument("--visual-model-key", required=False, help="Stable visual model key. Defaults to official loadName.")
    parser.add_argument("--visual-model-version", default="1", help="Visual model version independent from official definition version.")
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])


def main():
    args = parse_args()
    definition_path = os.path.abspath(args.definition)
    output_path = os.path.abspath(args.out)

    if not os.path.exists(definition_path):
        raise FileNotFoundError("Labware definition does not exist: {}".format(definition_path))
    if not output_path.lower().endswith(".blend"):
        raise ValueError("--out must point to a .blend file: {}".format(output_path))

    with open(definition_path, "r", encoding="utf-8") as handle:
        definition = json.load(handle)

    load_name = definition.get("parameters", {}).get("loadName")
    if not isinstance(load_name, str) or load_name == "":
        raise ValueError("Definition is missing parameters.loadName: {}".format(definition_path))

    dimensions = get_dimensions(definition)
    wells = definition.get("wells", {})
    if not isinstance(wells, dict):
        raise ValueError("Definition wells must be an object: {}".format(definition_path))

    reset_scene()
    configure_scene()

    root_name = to_upper_snake(load_name)
    root = create_empty(root_name, (0, 0, 0), "PLAIN_AXES", 0.015)
    root["fdt_asset_kind"] = "official_labware_template"
    root["fdt_source"] = "opentrons_shared_data"
    root["fdt_load_name"] = load_name
    root["fdt_template_version"] = int(args.template_version)
    root["fdt_authoring_status"] = "generated-placeholder"
    root["fdt_visual_model_key"] = args.visual_model_key or load_name
    root["fdt_visual_model_version"] = int(args.visual_model_version)
    root["fdt_official_definition_key"] = "{}/{}/{}".format(definition.get("namespace", ""), load_name, definition.get("version", 0))
    root["fdt_official_definition_version"] = int(definition.get("version", 0))
    root["fdt_official_schema_version"] = int(definition.get("schemaVersion", 0))
    root["fdt_namespace"] = definition.get("namespace", "")
    root["fdt_version"] = int(definition.get("version", 0))
    root["fdt_schema_version"] = int(definition.get("schemaVersion", 0))
    root["fdt_dimensions_mm"] = "{:.4f},{:.4f},{:.4f}".format(dimensions["x"], dimensions["y"], dimensions["z"])

    archetype_id = infer_labware_archetype(definition)
    materials = create_archetype_materials(args.material_archetypes, archetype_id)
    root["fdt_material_archetype"] = archetype_id

    body = create_box_mesh(
        "{}_BODY_REFERENCE_MESH".format(root_name),
        dimensions["x"] * MM_TO_M,
        dimensions["y"] * MM_TO_M,
        dimensions["z"] * MM_TO_M,
        get_material(materials, "MAT_LABWARE_BODY_REFERENCE", "MAT_TIPRACK_BODY", "MAT_ADAPTER_BODY", "MAT_LID_BODY"),
    )
    body.parent = root
    body["fdt_role"] = "body_reference_box"
    body["fdt_units"] = "meters_from_official_mm"

    anchors_root = create_empty("WELL_ANCHORS", (0, 0, 0), "PLAIN_AXES", 0.01)
    anchors_root.parent = root
    anchors_root["fdt_role"] = "well_anchor_group"

    well_names = get_ordered_well_names(definition, wells)
    for index, well_name in enumerate(well_names[: max(args.max_well_anchors, 0)]):
        well = wells[well_name]
        anchor = create_well_anchor(well_name, well)
        anchor.parent = anchors_root
        anchor["fdt_role"] = "well_anchor"
        anchor["fdt_well_name"] = well_name
        anchor["fdt_well_index"] = index
        if well_name == "A1":
            create_a1_marker(well_name, well, get_material(materials, "MAT_DEBUG_A1_MARKER", "MAT_DEBUG_WELL_ANCHOR")).parent = anchors_root

    create_reference_well_markers(root, wells, get_material(materials, "MAT_DEBUG_WELL_ANCHOR", "MAT_INTERACTIVE_WELL_SURFACE"), well_names)
    ensure_output_directory(output_path)
    bpy.ops.wm.save_as_mainfile(filepath=output_path)
    print("Generated labware template: {}".format(output_path))
    print("Source loadName: {} ({} wells)".format(load_name, len(well_names)))


def get_dimensions(definition):
    dimensions = definition.get("dimensions")
    if isinstance(dimensions, dict):
        return {
            "x": float(dimensions["xDimension"]),
            "y": float(dimensions["yDimension"]),
            "z": float(dimensions["zDimension"]),
        }

    extents = definition.get("extents", {}).get("total")
    if isinstance(extents, dict):
        a = extents["backLeftBottom"]
        b = extents["frontRightTop"]
        return {
            "x": abs(float(b["x"]) - float(a["x"])),
            "y": abs(float(b["y"]) - float(a["y"])),
            "z": abs(float(b["z"]) - float(a["z"])),
        }

    raise ValueError("Definition is missing dimensions/extents.")


def reset_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()


def configure_scene():
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 0.001
    bpy.context.scene.render.engine = "CYCLES"
    bpy.context.scene.view_settings.view_transform = "Filmic"


def make_material(name, color, alpha=1.0):
    material = bpy.data.materials.new(name=name)
    material.use_nodes = True
    material.diffuse_color = color
    material["fdt_material_role"] = name
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = 0.58
        bsdf.inputs["Metallic"].default_value = 0.0
        if alpha < 1.0:
            bsdf.inputs["Alpha"].default_value = alpha
            material.blend_method = "BLEND"
            material.use_screen_refraction = True
    return material


def create_archetype_materials(archetypes_path, archetype_id):
    slots = load_archetype_slots(archetypes_path, archetype_id)
    return {slot: make_material(slot, color_for_material(slot), alpha_for_material(slot)) for slot in slots}


def load_archetype_slots(archetypes_path, archetype_id):
    if archetypes_path and os.path.exists(archetypes_path):
        with open(archetypes_path, "r", encoding="utf-8") as handle:
            catalog = json.load(handle)
        for archetype in catalog.get("archetypes", []):
            if archetype.get("id") == archetype_id:
                return list(archetype.get("slots", []))
    return [
        "MAT_LABWARE_BODY",
        "MAT_LABWARE_BODY_REFERENCE",
        "MAT_LABWARE_ACCENT",
        "MAT_LABWARE_WELL_SURFACE",
        "MAT_INTERACTIVE_LABWARE_BODY",
        "MAT_INTERACTIVE_WELL_SURFACE",
        "MAT_DEBUG_WELL_ANCHOR",
        "MAT_DEBUG_A1_MARKER",
    ]


def infer_labware_archetype(definition):
    parameters = definition.get("parameters", {})
    load_name = str(parameters.get("loadName", "")).lower()
    quirks = [str(quirk).lower() for quirk in parameters.get("quirks", [])]
    if parameters.get("isTiprack") is True or "tiprack" in load_name:
        return "tiprack"
    if "adapter" in load_name:
        return "adapter"
    if parameters.get("isLid") is True or "lid" in load_name or "lid" in quirks:
        return "lid"
    return "labware"


def color_for_material(name):
    if name.startswith("MAT_DEBUG_"):
        return (1.0, 0.72, 0.18, 1.0)
    if name.startswith("MAT_INTERACTIVE_"):
        return (0.24, 0.68, 1.0, 1.0)
    if "CLEAR" in name or "LIQUID" in name:
        return (0.65, 0.9, 1.0, 0.38)
    if "BLACK" in name or "BASE" in name:
        return (0.02, 0.025, 0.03, 1.0)
    if "TIP_1000UL_BLUE" in name:
        return (0.0, 0.28, 0.85, 1.0)
    if "TIP_200UL_YELLOW" in name:
        return (1.0, 0.78, 0.08, 1.0)
    if "TIP_20UL_GREEN" in name:
        return (0.05, 0.68, 0.32, 1.0)
    if "TIP_50UL_WHITE" in name:
        return (0.94, 0.95, 0.93, 1.0)
    if "REFERENCE" in name:
        return (0.15, 0.75, 0.72, 0.34)
    return (0.78, 0.83, 0.86, 1.0)


def alpha_for_material(name):
    return color_for_material(name)[3]


def get_material(materials, *names):
    for name in names:
        if name in materials:
            return materials[name]
    return next(iter(materials.values()))


def create_empty(name, location, display_type, display_size):
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = display_type
    empty.empty_display_size = display_size
    empty.location = location
    bpy.context.collection.objects.link(empty)
    return empty


def create_box_mesh(name, x, y, z, material):
    vertices = [
        (0, 0, 0),
        (x, 0, 0),
        (x, y, 0),
        (0, y, 0),
        (0, 0, z),
        (x, 0, z),
        (x, y, z),
        (0, y, z),
    ]
    faces = [
        (0, 1, 2, 3),
        (4, 7, 6, 5),
        (0, 4, 5, 1),
        (1, 5, 6, 2),
        (2, 6, 7, 3),
        (3, 7, 4, 0),
    ]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(material)
    bpy.context.collection.objects.link(obj)
    return obj


def create_well_anchor(well_name, well):
    return create_empty(
        "WELL_{}_ANCHOR".format(to_upper_snake(well_name)),
        (
            float(well.get("x", 0)) * MM_TO_M,
            float(well.get("y", 0)) * MM_TO_M,
            float(well.get("z", 0)) * MM_TO_M,
        ),
        "SPHERE",
        0.006,
    )


def create_a1_marker(well_name, well, material):
    radius = well_radius(well) * MM_TO_M
    depth = max(float(well.get("depth", 1)) * MM_TO_M, 0.001)
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=32,
        radius=max(radius, 0.001),
        depth=min(depth, 0.008),
        location=(
            float(well.get("x", 0)) * MM_TO_M,
            float(well.get("y", 0)) * MM_TO_M,
            float(well.get("z", 0)) * MM_TO_M,
        ),
    )
    marker = bpy.context.object
    marker.name = "WELL_{}_REFERENCE_MESH".format(to_upper_snake(well_name))
    marker.data.name = marker.name
    marker.data.materials.append(material)
    marker["fdt_role"] = "a1_visual_marker"
    return marker


def create_reference_well_markers(root, wells, material, well_names):
    sample_names = [name for name in ["A1", "B1", "A2"] if name in wells]
    if not sample_names and well_names:
        sample_names = [well_names[0]]
    for well_name in sample_names:
        if well_name == "A1":
            continue
        marker = create_a1_marker(well_name, wells[well_name], material)
        marker.name = "WELL_{}_REFERENCE_MESH".format(to_upper_snake(well_name))
        marker.data.name = marker.name
        marker.parent = root
        marker["fdt_role"] = "sample_well_visual_marker"


def get_ordered_well_names(definition, wells):
    ordering = definition.get("ordering")
    if isinstance(ordering, list):
        names = []
        for column in ordering:
            if isinstance(column, list):
                names.extend(name for name in column if name in wells)
        if names:
            return names
    return sorted(wells.keys(), key=well_sort_key)


def well_sort_key(name):
    match = re.match(r"^([A-Z]+)([0-9]+)$", name)
    if match is None:
        return (name, 0)
    return (match.group(1), int(match.group(2)))


def well_radius(well):
    if "diameter" in well:
        return float(well["diameter"]) / 2
    if "xDimension" in well and "yDimension" in well:
        return min(float(well["xDimension"]), float(well["yDimension"])) / 2
    return math.sqrt(float(well.get("totalLiquidVolume", 1))) / 4


def to_upper_snake(value):
    return re.sub(r"[^A-Za-z0-9]+", "_", value).strip("_").upper()


def ensure_output_directory(file_path):
    directory = os.path.dirname(file_path)
    if directory:
        os.makedirs(directory, exist_ok=True)


if __name__ == "__main__":
    main()
