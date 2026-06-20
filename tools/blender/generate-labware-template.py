import argparse
import json
import math
import os
import re
import sys

import bpy


MM_TO_M = 0.001
ZERO_VECTOR = {"x": 0.0, "y": 0.0, "z": 0.0}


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
        help="Maximum number of wells to create semantic anchors for. Each selected well gets bottom, center, and top anchors. Default: 384.",
    )
    parser.add_argument(
        "--material-archetypes",
        required=False,
        help="Path to project-owned material archetype JSON. Materials are visual/interaction projection data, not official Opentrons facts.",
    )
    parser.add_argument(
        "--mesh-mode",
        choices=["reference", "draft"],
        default="reference",
        help="reference creates a dimension box and authoring markers. draft creates a low-poly mesh with official well cutouts.",
    )
    parser.add_argument("--template-version", default="1", help="Project template schema version written to the root empty.")
    parser.add_argument("--anchor-schema-version", default="2", help="Project semantic anchor schema version written to the root empty.")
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
    well_names = get_ordered_well_names(definition, wells)

    reset_scene()
    configure_scene()

    root_name = to_upper_snake(load_name)
    root = create_empty(root_name, (0, 0, 0), "PLAIN_AXES", 0.015)
    root["fdt_asset_kind"] = "official_labware_template"
    root["fdt_source"] = "opentrons_shared_data"
    root["fdt_load_name"] = load_name
    root["fdt_template_version"] = int(args.template_version)
    root["fdt_anchor_schema_version"] = int(args.anchor_schema_version)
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
    root["fdt_mesh_mode"] = args.mesh_mode
    write_official_labware_metadata(root, definition, dimensions, wells)

    archetype_id = infer_labware_archetype(definition)
    materials = create_archetype_materials(args.material_archetypes, archetype_id)
    root["fdt_material_archetype"] = archetype_id

    export_root = create_empty("EXPORT", (0, 0, 0), "PLAIN_AXES", 0.012)
    export_root.parent = root
    export_root["fdt_role"] = "export_group"

    helpers_root = create_empty("HELPERS", (0, 0, 0), "PLAIN_AXES", 0.012)
    helpers_root.parent = root
    helpers_root["fdt_role"] = "helper_group"

    interaction_root = create_empty("INTERACTION", (0, 0, 0), "PLAIN_AXES", 0.012)
    interaction_root.parent = root
    interaction_root["fdt_role"] = "interaction_group"

    if args.mesh_mode == "draft":
        body = create_draft_body_for_archetype(root_name, dimensions, wells, materials, archetype_id)
        body.parent = export_root
        body["fdt_role"] = "generated_draft_body"
        body["fdt_units"] = "meters_from_official_mm"
    else:
        body = create_box_mesh(
            "{}_BODY_REFERENCE_MESH".format(root_name),
            dimensions["x"] * MM_TO_M,
            dimensions["y"] * MM_TO_M,
            dimensions["z"] * MM_TO_M,
            get_material(materials, "MAT_LABWARE_BODY_REFERENCE", "MAT_TIPRACK_BODY", "MAT_ADAPTER_BODY", "MAT_LID_BODY"),
        )
        body.parent = helpers_root
        body["fdt_role"] = "body_reference_box"
        body["fdt_units"] = "meters_from_official_mm"

    create_frame_anchors(helpers_root, dimensions, definition)
    create_well_anchors(
        helpers_root,
        definition,
        wells,
        well_names,
        args.max_well_anchors,
        args.mesh_mode == "reference",
        materials,
    )
    create_stacking_anchors(helpers_root, definition)
    create_gripper_anchors(helpers_root, definition, dimensions)

    if args.mesh_mode == "reference":
        markers_root = create_empty("WELL_REFERENCE_MARKERS", (0, 0, 0), "PLAIN_AXES", 0.01)
        markers_root.parent = helpers_root
        markers_root["fdt_role"] = "well_reference_marker_group"
        create_reference_well_markers(markers_root, wells, get_material(materials, "MAT_DEBUG_WELL_ANCHOR", "MAT_INTERACTIVE_WELL_SURFACE"), well_names)
    ensure_output_directory(output_path)
    bpy.ops.wm.save_as_mainfile(filepath=output_path)
    print("Generated labware template: {}".format(output_path))
    print("Source loadName: {} ({} wells, mesh mode: {})".format(load_name, len(well_names), args.mesh_mode))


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


def write_official_labware_metadata(root, definition, dimensions, wells):
    parameters = definition.get("parameters", {})
    corner_offset = get_vector(definition.get("cornerOffsetFromSlot"))
    allowed_roles = definition.get("allowedRoles", [])
    quirks = parameters.get("quirks", [])
    gripper_incompatible = "gripperIncompatible" in quirks

    root["fdt_well_count"] = len(wells)
    root["fdt_dimensions_mm"] = format_vector(dimensions)
    root["fdt_corner_offset_from_slot_mm"] = format_vector(corner_offset)
    root["fdt_allowed_roles_json"] = compact_json(allowed_roles if isinstance(allowed_roles, list) else [])
    root["fdt_quirks_json"] = compact_json(quirks if isinstance(quirks, list) else [])
    root["fdt_is_tiprack"] = bool(parameters.get("isTiprack", False))
    root["fdt_is_deck_slot_compatible"] = bool(parameters.get("isDeckSlotCompatible", True))
    root["fdt_is_magnetic_module_compatible"] = bool(parameters.get("isMagneticModuleCompatible", False))
    root["fdt_stack_limit"] = int(definition.get("stackLimit", 0) or 0)
    root["fdt_gripper_compatible"] = not gripper_incompatible
    root["fdt_has_grip_height"] = is_number(definition.get("gripHeightFromLabwareBottom"))
    root["fdt_has_gripper_offsets"] = isinstance(definition.get("gripperOffsets"), dict) and len(definition.get("gripperOffsets", {})) > 0
    if is_number(definition.get("gripForce")):
        root["fdt_grip_force"] = float(definition["gripForce"])
    if is_number(definition.get("gripHeightFromLabwareBottom")):
        root["fdt_grip_height_from_labware_bottom_mm"] = float(definition["gripHeightFromLabwareBottom"])
    if is_number(parameters.get("tipLength")):
        root["fdt_tip_length_mm"] = float(parameters["tipLength"])
    if is_number(parameters.get("tipOverlap")):
        root["fdt_tip_overlap_mm"] = float(parameters["tipOverlap"])


def create_frame_anchors(helpers_root, dimensions, definition):
    frame_root = create_empty("FRAME_ANCHORS", (0, 0, 0), "PLAIN_AXES", 0.01)
    frame_root.parent = helpers_root
    frame_root["fdt_role"] = "frame_anchor_group"
    frame_root["fdt_source"] = "official_dimensions_and_corner_offset"

    corner_offset = get_vector(definition.get("cornerOffsetFromSlot"))
    create_semantic_anchor(frame_root, "LABWARE_ORIGIN_ANCHOR", ZERO_VECTOR, "labware_origin")
    create_semantic_anchor(frame_root, "SLOT_ORIGIN_ANCHOR", negate_vector(corner_offset), "slot_origin_from_corner_offset")
    create_semantic_anchor(
        frame_root,
        "FOOTPRINT_CENTER_ANCHOR",
        {"x": dimensions["x"] / 2, "y": dimensions["y"] / 2, "z": 0},
        "footprint_center",
        "CIRCLE",
    )
    create_semantic_anchor(
        frame_root,
        "BOUNDS_CENTER_ANCHOR",
        {"x": dimensions["x"] / 2, "y": dimensions["y"] / 2, "z": dimensions["z"] / 2},
        "bounds_center",
        "CUBE",
    )
    create_semantic_anchor(
        frame_root,
        "BOTTOM_CENTER_ANCHOR",
        {"x": dimensions["x"] / 2, "y": dimensions["y"] / 2, "z": 0},
        "bottom_center",
        "SPHERE",
    )
    create_semantic_anchor(
        frame_root,
        "TOP_CENTER_ANCHOR",
        {"x": dimensions["x"] / 2, "y": dimensions["y"] / 2, "z": dimensions["z"]},
        "top_center",
        "SPHERE",
    )
    create_semantic_anchor(frame_root, "BOUNDS_MIN_ANCHOR", ZERO_VECTOR, "bounds_min", "PLAIN_AXES")
    create_semantic_anchor(frame_root, "BOUNDS_MAX_ANCHOR", dimensions, "bounds_max", "PLAIN_AXES")


def create_well_anchors(helpers_root, definition, wells, well_names, max_well_anchors, include_reference_marker, materials):
    anchors_root = create_empty("WELL_ANCHORS", (0, 0, 0), "PLAIN_AXES", 0.01)
    anchors_root.parent = helpers_root
    anchors_root["fdt_role"] = "well_anchor_group"
    anchors_root["fdt_source"] = "official_wells"
    anchors_root["fdt_well_count"] = len(well_names)
    anchors_root["fdt_generated_well_count"] = min(len(well_names), max(max_well_anchors, 0))

    for index, well_name in enumerate(well_names[: max(max_well_anchors, 0)]):
        well = wells[well_name]
        bottom = well_anchor_vector(well)
        depth = float(well.get("depth", 0) or 0)
        center = {"x": bottom["x"], "y": bottom["y"], "z": bottom["z"] + depth / 2}
        top = {"x": bottom["x"], "y": bottom["y"], "z": bottom["z"] + depth}

        anchor = create_well_anchor(well_name, well, "", bottom, "well_bottom_anchor")
        anchor.parent = anchors_root
        write_well_anchor_metadata(anchor, well_name, well, index, "bottom")

        center_anchor = create_well_anchor(well_name, well, "CENTER", center, "well_center_anchor")
        center_anchor.parent = anchors_root
        write_well_anchor_metadata(center_anchor, well_name, well, index, "center")

        top_anchor = create_well_anchor(well_name, well, "TOP", top, "well_top_anchor")
        top_anchor.parent = anchors_root
        write_well_anchor_metadata(top_anchor, well_name, well, index, "top")

        if include_reference_marker and well_name == "A1":
            create_a1_marker(well_name, well, get_material(materials, "MAT_DEBUG_A1_MARKER", "MAT_DEBUG_WELL_ANCHOR")).parent = anchors_root


def create_stacking_anchors(helpers_root, definition):
    dimensions = get_dimensions(definition)
    stack_root = create_empty("STACK_ANCHORS", (0, 0, 0), "PLAIN_AXES", 0.01)
    stack_root.parent = helpers_root
    stack_root["fdt_role"] = "stack_anchor_group"
    stack_root["fdt_source"] = "official_dimensions_and_stacking_offsets"

    create_semantic_anchor(stack_root, "STACK_TOP_ORIGIN_ANCHOR", {"x": 0, "y": 0, "z": dimensions["z"]}, "stack_top_origin")
    create_semantic_anchor(
        stack_root,
        "STACK_TOP_CENTER_ANCHOR",
        {"x": dimensions["x"] / 2, "y": dimensions["y"] / 2, "z": dimensions["z"]},
        "stack_top_center",
        "SPHERE",
    )

    labware_offsets = definition.get("stackingOffsetWithLabware", {})
    if isinstance(labware_offsets, dict) and labware_offsets:
        offset_root = create_empty("STACKING_OFFSET_WITH_LABWARE", (0, 0, 0), "PLAIN_AXES", 0.008)
        offset_root.parent = stack_root
        offset_root["fdt_role"] = "stacking_offset_with_labware_group"
        for parent_load_name, offset in sorted(labware_offsets.items()):
            create_stacking_offset_anchor(offset_root, "LABWARE", parent_load_name, offset)

    module_offsets = definition.get("stackingOffsetWithModule", {})
    if isinstance(module_offsets, dict) and module_offsets:
        offset_root = create_empty("STACKING_OFFSET_WITH_MODULE", (0, 0, 0), "PLAIN_AXES", 0.008)
        offset_root.parent = stack_root
        offset_root["fdt_role"] = "stacking_offset_with_module_group"
        for module_key, offset in sorted(module_offsets.items()):
            create_stacking_offset_anchor(offset_root, "MODULE", module_key, offset)


def create_stacking_offset_anchor(parent, target_kind, target_key, offset):
    vector = get_vector(offset)
    anchor = create_semantic_anchor(
        parent,
        "STACK_ON_{}_{}_ANCHOR".format(target_kind, to_upper_snake(target_key)),
        vector,
        "official_stacking_offset",
        "ARROWS",
    )
    anchor["fdt_target_kind"] = target_kind.lower()
    anchor["fdt_target_key"] = str(target_key)


def create_gripper_anchors(helpers_root, definition, dimensions):
    parameters = definition.get("parameters", {})
    quirks = parameters.get("quirks", [])
    gripper_incompatible = "gripperIncompatible" in quirks
    grip_height = definition.get("gripHeightFromLabwareBottom")
    grip_force = definition.get("gripForce")
    offsets = definition.get("gripperOffsets", {})

    gripper_root = create_empty("GRIPPER_ANCHORS", (0, 0, 0), "PLAIN_AXES", 0.01)
    gripper_root.parent = helpers_root
    gripper_root["fdt_role"] = "gripper_anchor_group"
    gripper_root["fdt_source"] = "official_grip_fields"
    gripper_root["fdt_gripper_compatible"] = not gripper_incompatible
    gripper_root["fdt_has_grip_height"] = is_number(grip_height)
    gripper_root["fdt_has_gripper_offsets"] = isinstance(offsets, dict) and len(offsets) > 0
    gripper_root["fdt_grip_face_axis"] = "local_y"
    gripper_root["fdt_grip_face_axis_source"] = "project_flex_gripper_semantics"
    if is_number(grip_force):
        gripper_root["fdt_grip_force"] = float(grip_force)
    if is_number(grip_height):
        gripper_root["fdt_grip_height_from_labware_bottom_mm"] = float(grip_height)
    if gripper_incompatible:
        gripper_root["fdt_gripper_incompatible_reason"] = "parameters.quirks includes gripperIncompatible"
        return

    if is_number(grip_height):
        grip_center = {"x": dimensions["x"] / 2, "y": dimensions["y"] / 2, "z": float(grip_height)}
        center_anchor = create_semantic_anchor(gripper_root, "GRIP_CENTER_ANCHOR", grip_center, "grip_center", "SPHERE")
        write_grip_helper_metadata(center_anchor, "center")
        negative_face_anchor = create_semantic_anchor(
            gripper_root,
            "GRIP_NEG_Y_FACE_ANCHOR",
            {"x": dimensions["x"] / 2, "y": 0, "z": float(grip_height)},
            "grip_negative_y_face",
            "SINGLE_ARROW",
        )
        write_grip_helper_metadata(negative_face_anchor, "negative_y")
        positive_face_anchor = create_semantic_anchor(
            gripper_root,
            "GRIP_POS_Y_FACE_ANCHOR",
            {"x": dimensions["x"] / 2, "y": dimensions["y"], "z": float(grip_height)},
            "grip_positive_y_face",
            "SINGLE_ARROW",
        )
        write_grip_helper_metadata(positive_face_anchor, "positive_y")
        if isinstance(offsets, dict) and offsets:
            create_gripper_pose_anchors(gripper_root, grip_center, offsets)
    elif isinstance(offsets, dict) and offsets:
        create_gripper_offset_vector_anchors(gripper_root, offsets)


def write_grip_helper_metadata(anchor, grip_point):
    anchor["fdt_source"] = "official_derived_helper"
    anchor["fdt_derived_from"] = "dimensions + gripHeightFromLabwareBottom"
    anchor["fdt_grip_point"] = grip_point
    anchor["fdt_grip_face_axis"] = "local_y"
    anchor["fdt_project_assumption"] = "Flex gripper pads contact labware local Y faces."


def create_gripper_pose_anchors(parent, grip_center, offsets):
    pose_root = create_empty("GRIPPER_POSE_ANCHORS", (0, 0, 0), "PLAIN_AXES", 0.008)
    pose_root.parent = parent
    pose_root["fdt_role"] = "gripper_pose_anchor_group"
    pose_root["fdt_source"] = "grip_height_plus_official_gripper_offsets"
    for profile, profile_offsets in sorted(offsets.items()):
        if not isinstance(profile_offsets, dict):
            continue
        for action_key, role_suffix in (("pickUpOffset", "pickup"), ("dropOffset", "drop")):
            if action_key not in profile_offsets:
                continue
            offset = get_vector(profile_offsets[action_key])
            pose = add_vectors(grip_center, offset)
            anchor = create_semantic_anchor(
                pose_root,
                "GRIP_{}_{}_ANCHOR".format(to_upper_snake(profile), role_suffix.upper()),
                pose,
                "gripper_{}_pose".format(role_suffix),
                "ARROWS",
            )
            anchor["fdt_gripper_offset_profile"] = str(profile)
            anchor["fdt_gripper_offset_action"] = action_key
            anchor["fdt_gripper_offset_mm"] = format_vector(offset)


def create_gripper_offset_vector_anchors(parent, offsets):
    offset_root = create_empty("GRIPPER_OFFSET_VECTORS", (0, 0, 0), "PLAIN_AXES", 0.008)
    offset_root.parent = parent
    offset_root["fdt_role"] = "gripper_offset_vector_group"
    offset_root["fdt_source"] = "official_gripper_offsets_without_grip_height"
    offset_root["fdt_note"] = "Offset vectors are not complete grip poses without gripHeightFromLabwareBottom."
    for profile, profile_offsets in sorted(offsets.items()):
        if not isinstance(profile_offsets, dict):
            continue
        for action_key, role_suffix in (("pickUpOffset", "pickup"), ("dropOffset", "drop")):
            if action_key not in profile_offsets:
                continue
            offset = get_vector(profile_offsets[action_key])
            anchor = create_semantic_anchor(
                offset_root,
                "GRIP_{}_{}_OFFSET_VECTOR_ANCHOR".format(to_upper_snake(profile), role_suffix.upper()),
                offset,
                "gripper_{}_offset_vector".format(role_suffix),
                "ARROWS",
            )
            anchor["fdt_gripper_offset_profile"] = str(profile)
            anchor["fdt_gripper_offset_action"] = action_key
            anchor["fdt_gripper_offset_mm"] = format_vector(offset)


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
    if "adapter" in load_name:
        return "adapter"
    if parameters.get("isLid") is True or "lid" in load_name or "lid" in quirks:
        return "lid"
    if parameters.get("isTiprack") is True or "tiprack" in load_name:
        return "tiprack"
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


def create_semantic_anchor(parent, name, vector_mm, role, display_type="PLAIN_AXES", display_size=0.006):
    anchor = create_empty(name, mm_to_m_location(vector_mm), display_type, display_size)
    anchor.parent = parent
    anchor["fdt_role"] = role
    anchor["fdt_units"] = "meters_from_official_mm"
    anchor["fdt_position_mm"] = format_vector(vector_mm)
    return anchor


def write_well_anchor_metadata(anchor, well_name, well, index, point):
    anchor["fdt_role"] = "well_{}_anchor".format(point)
    anchor["fdt_well_name"] = well_name
    anchor["fdt_well_index"] = index
    anchor["fdt_well_point"] = point
    anchor["fdt_well_shape"] = str(well.get("shape", ""))
    anchor["fdt_well_depth_mm"] = float(well.get("depth", 0) or 0)
    anchor["fdt_well_total_liquid_volume"] = float(well.get("totalLiquidVolume", 0) or 0)
    if "diameter" in well:
        anchor["fdt_well_diameter_mm"] = float(well["diameter"])
    if "xDimension" in well:
        anchor["fdt_well_x_dimension_mm"] = float(well["xDimension"])
    if "yDimension" in well:
        anchor["fdt_well_y_dimension_mm"] = float(well["yDimension"])
    if "geometryDefinitionId" in well:
        anchor["fdt_geometry_definition_id"] = str(well["geometryDefinitionId"])


def get_vector(value):
    if isinstance(value, dict):
        return {
            "x": float(value.get("x", 0) or 0),
            "y": float(value.get("y", 0) or 0),
            "z": float(value.get("z", 0) or 0),
        }
    return dict(ZERO_VECTOR)


def well_anchor_vector(well):
    return {
        "x": float(well.get("x", 0) or 0),
        "y": float(well.get("y", 0) or 0),
        "z": float(well.get("z", 0) or 0),
    }


def mm_to_m_location(vector_mm):
    vector = get_vector(vector_mm)
    return (vector["x"] * MM_TO_M, vector["y"] * MM_TO_M, vector["z"] * MM_TO_M)


def add_vectors(a, b):
    av = get_vector(a)
    bv = get_vector(b)
    return {"x": av["x"] + bv["x"], "y": av["y"] + bv["y"], "z": av["z"] + bv["z"]}


def negate_vector(value):
    vector = get_vector(value)
    return {"x": -vector["x"], "y": -vector["y"], "z": -vector["z"]}


def format_vector(value):
    vector = get_vector(value)
    return "{:.4f},{:.4f},{:.4f}".format(vector["x"], vector["y"], vector["z"])


def compact_json(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def create_box_mesh(name, x, y, z, material):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x / 2, y / 2, z / 2))
    obj = bpy.context.object
    obj.name = name
    obj.data.name = name
    obj.dimensions = (x, y, z)
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=True)
    recalculate_normals(obj)
    obj.data.materials.append(material)
    return obj


def create_draft_body_for_archetype(root_name, dimensions, wells, materials, archetype_id):
    if archetype_id == "tiprack":
        return create_draft_tiprack_body(root_name, dimensions, wells, materials)
    if archetype_id == "adapter":
        return create_draft_adapter_body(root_name, dimensions, wells, materials)
    return create_draft_labware_body(root_name, dimensions, wells, materials)


def create_draft_tiprack_body(root_name, dimensions, wells, materials):
    return create_draft_labware_body(root_name, dimensions, wells, materials)


def create_draft_adapter_body(root_name, dimensions, wells, materials):
    return create_draft_labware_body(root_name, dimensions, wells, materials)


def create_draft_labware_body(root_name, dimensions, wells, materials):
    body_material = get_material(
        materials,
        "MAT_TIPRACK_BODY",
        "MAT_LABWARE_BODY",
        "MAT_ADAPTER_BODY",
        "MAT_LID_BODY",
        "MAT_LABWARE_BODY_REFERENCE",
    )
    skirt_material = get_material(
        materials,
        "MAT_TIPRACK_BASE_BLACK",
        "MAT_LABWARE_SKIRT",
        "MAT_ADAPTER_BODY",
        "MAT_LID_BODY",
        "MAT_LABWARE_BODY",
        "MAT_TIPRACK_BODY",
    )
    body = create_box_mesh(
        "{}_BODY_MESH".format(root_name),
        dimensions["x"] * MM_TO_M,
        dimensions["y"] * MM_TO_M,
        dimensions["z"] * MM_TO_M,
        body_material,
    )
    bevel_body_edges(body, 0.0012, 4)

    rectangular_cutters = []
    circular_cutters = []
    other_cutters = []
    well_count = len(wells)
    for well_name, well in wells.items():
        cutter = create_well_cutter(well_name, well, dimensions, well_count)
        if cutter is None:
            continue
        well_shape = str(well.get("shape", "circular")).lower()
        if well_shape == "rectangular":
            rectangular_cutters.append(cutter)
        elif well_shape == "circular":
            circular_cutters.append(cutter)
        else:
            other_cutters.append(cutter)

    cutters = []
    if rectangular_cutters:
        cutters.append(join_cutters("RECTANGULAR_WELL_CUTTERS_MESH", rectangular_cutters))
    if circular_cutters:
        cutters.append(join_cutters("CIRCULAR_WELL_CUTTERS_MESH", circular_cutters))
    cutters.extend(other_cutters)

    for cutter in cutters:
        modifier = body.modifiers.new("CUT_{}".format(to_upper_snake(cutter.name.replace("_MESH", ""))), "BOOLEAN")
        modifier.operation = "DIFFERENCE"
        modifier.object = cutter
        if hasattr(modifier, "solver"):
            modifier.solver = "EXACT"
        if hasattr(modifier, "use_hole_tolerant"):
            modifier.use_hole_tolerant = True
        bpy.context.view_layer.objects.active = body
        bpy.ops.object.select_all(action="DESELECT")
        body.select_set(True)
        try:
            bpy.ops.object.modifier_apply(modifier=modifier.name)
            recalculate_normals(body)
        except RuntimeError as error:
            print("Warning: failed to apply cutter for {}: {}".format(cutter.name, error))

    for cutter in cutters:
        bpy.data.objects.remove(cutter, do_unlink=True)

    skirt = create_skirt_mesh(root_name, dimensions, skirt_material)
    merge_mesh_object(body, skirt)
    shade_flat(body)
    return body


def join_cutters(name, cutters):
    if len(cutters) == 1:
        cutters[0].name = name
        cutters[0].data.name = name
        return cutters[0]
    bpy.ops.object.select_all(action="DESELECT")
    for cutter in cutters:
        cutter.select_set(True)
    bpy.context.view_layer.objects.active = cutters[0]
    bpy.ops.object.join()
    joined = bpy.context.object
    joined.name = name
    joined.data.name = name
    return joined


def bevel_body_edges(obj, width, segments):
    modifier = obj.modifiers.new("BODY_EDGE_BEVEL", "BEVEL")
    modifier.width = width
    modifier.segments = segments
    modifier.affect = "EDGES"
    modifier.profile = 0.5
    modifier.harden_normals = True
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=modifier.name)


def create_well_cutter(well_name, well, dimensions, well_count):
    x = float(well.get("x", 0)) * MM_TO_M
    y = float(well.get("y", 0)) * MM_TO_M
    well_bottom_mm = float(well.get("z", 0))
    well_depth_mm = max(float(well.get("depth", dimensions["z"])), 1.0)
    z_bottom = max(well_bottom_mm - 0.5, 0) * MM_TO_M
    z_top = max(dimensions["z"] + 2.0, well_bottom_mm + well_depth_mm + 2.0) * MM_TO_M
    z_center = z_bottom + (z_top - z_bottom) / 2
    cutter_depth = z_top - z_bottom
    shape = str(well.get("shape", "circular")).lower()

    if shape == "circular":
        cutter_padding = 0.00008
        radius = max(float(well.get("diameter", 1)) * MM_TO_M / 2 + cutter_padding, 0.0005)
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=circular_cutter_vertices(well_count, radius),
            radius=radius,
            depth=cutter_depth,
            location=(x, y, z_center),
        )
        cutter = bpy.context.object
        recalculate_normals(cutter)
    elif shape == "rectangular":
        cutter_padding = 0.00015
        sx = max(float(well.get("xDimension", 1)) * MM_TO_M + cutter_padding * 2, 0.0005)
        sy = max(float(well.get("yDimension", 1)) * MM_TO_M + cutter_padding * 2, 0.0005)
        cutter = create_box_mesh("CUTTER_{}_MESH".format(to_upper_snake(well_name)), sx, sy, cutter_depth, make_material("MAT_TEMP_CUTTER", (1, 0, 0, 1)))
        cutter.location = (x - sx / 2, y - sy / 2, z_bottom)
        return cutter
    else:
        return None

    cutter.name = "CUTTER_{}_MESH".format(to_upper_snake(well_name))
    cutter.data.name = cutter.name
    return cutter


def circular_cutter_vertices(well_count, radius):
    if well_count >= 384:
        return 12
    if radius < 0.0016:
        return 12
    if well_count >= 96 or radius < 0.003:
        return 20
    if well_count >= 24:
        return 28
    return 36


def create_skirt_mesh(root_name, dimensions, material):
    overhang = 0.001
    skirt_height = 0.001
    skirt = create_box_mesh(
        "{}_SKIRT_MESH".format(root_name),
        dimensions["x"] * MM_TO_M + overhang * 2,
        dimensions["y"] * MM_TO_M + overhang * 2,
        skirt_height,
        material,
    )
    skirt.location = (-overhang, -overhang, 0)
    skirt["fdt_role"] = "generated_draft_skirt"
    return skirt


def merge_mesh_object(target, source):
    bpy.ops.object.select_all(action="DESELECT")
    target.select_set(True)
    source.select_set(True)
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.join()
    target.name = target.name
    target.data.name = target.name


def shade_flat(obj):
    for polygon in obj.data.polygons:
        polygon.use_smooth = False


def recalculate_normals(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def create_well_anchor(well_name, well, suffix, vector_mm, role):
    suffix_text = "_{}".format(suffix) if suffix else ""
    display_type = "SPHERE" if suffix == "" else "PLAIN_AXES"
    anchor = create_empty(
        "WELL_{}{}_ANCHOR".format(to_upper_snake(well_name), suffix_text),
        mm_to_m_location(vector_mm),
        display_type,
        0.006 if suffix == "" else 0.004,
    )
    anchor["fdt_role"] = role
    anchor["fdt_units"] = "meters_from_official_mm"
    anchor["fdt_position_mm"] = format_vector(vector_mm)
    return anchor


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
