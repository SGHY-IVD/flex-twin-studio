import argparse
import importlib.util
import json
import os
import sys

import bpy


ANCHOR_SCHEMA_VERSION = 2
MANAGED_HELPER_GROUPS = {
    "FRAME_ANCHORS",
    "WELL_ANCHORS",
    "STACK_ANCHORS",
    "GRIPPER_ANCHORS",
    "WELL_REFERENCE_MARKERS",
}


def parse_args():
    parser = argparse.ArgumentParser(
        description="Migrate generated labware semantic anchors in an existing Blender source file without touching EXPORT meshes."
    )
    parser.add_argument("--definition", required=True, help="Path to an official labware definition JSON file.")
    parser.add_argument(
        "--max-well-anchors",
        type=int,
        default=384,
        help="Maximum number of wells to create semantic anchors for. Default: 384.",
    )
    parser.add_argument(
        "--anchor-schema-version",
        type=int,
        default=ANCHOR_SCHEMA_VERSION,
        help="Project semantic anchor schema version written to the root empty. Default: 2.",
    )
    parser.add_argument("--out", required=False, help="Optional output .blend path. Defaults to overwriting the opened .blend file.")
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])


def main():
    args = parse_args()
    definition_path = os.path.abspath(args.definition)
    if not os.path.exists(definition_path):
        raise FileNotFoundError("Labware definition does not exist: {}".format(definition_path))

    helpers = load_template_helpers()
    with open(definition_path, "r", encoding="utf-8") as handle:
        definition = json.load(handle)

    load_name = definition.get("parameters", {}).get("loadName")
    if not isinstance(load_name, str) or load_name == "":
        raise ValueError("Definition is missing parameters.loadName: {}".format(definition_path))

    root = find_labware_root(load_name, helpers)
    if root is None:
        raise ValueError("Could not find labware root for loadName '{}' in opened .blend.".format(load_name))

    dimensions = helpers.get_dimensions(definition)
    wells = definition.get("wells", {})
    if not isinstance(wells, dict):
        raise ValueError("Definition wells must be an object: {}".format(definition_path))
    well_names = helpers.get_ordered_well_names(definition, wells)

    helpers_root = find_or_create_child(root, "HELPERS", helpers)
    helpers_root["fdt_role"] = "helper_group"

    export_mesh_fingerprints_before = mesh_fingerprints_under(root, "EXPORT")
    deleted_groups = remove_managed_helper_groups(helpers_root)

    root["fdt_anchor_schema_version"] = int(args.anchor_schema_version)
    root["fdt_anchor_migration"] = "labware-anchors-v{}".format(args.anchor_schema_version)
    root["fdt_anchor_migration_source"] = "tools/blender/migrate-labware-anchors.py"
    helpers.write_official_labware_metadata(root, definition, dimensions, wells)

    helpers.create_frame_anchors(helpers_root, dimensions, definition)
    helpers.create_well_anchors(helpers_root, definition, wells, well_names, args.max_well_anchors, False, {})
    helpers.create_stacking_anchors(helpers_root, definition)
    helpers.create_gripper_anchors(helpers_root, definition, dimensions)

    export_mesh_fingerprints_after = mesh_fingerprints_under(root, "EXPORT")
    if export_mesh_fingerprints_before != export_mesh_fingerprints_after:
        raise RuntimeError("EXPORT mesh fingerprints changed during anchor migration. This migration must not touch mesh data.")

    output_path = os.path.abspath(args.out) if args.out else bpy.data.filepath
    if output_path == "":
        raise ValueError("Opened .blend has no filepath. Provide --out.")
    bpy.ops.wm.save_as_mainfile(filepath=output_path)

    print("Migrated labware anchors: {}".format(output_path))
    print("Source loadName: {} ({} wells, {} managed groups replaced)".format(load_name, len(well_names), len(deleted_groups)))
    print("Protected EXPORT meshes: {}".format(len(export_mesh_fingerprints_after)))


def load_template_helpers():
    script_path = os.path.join(os.path.dirname(__file__), "generate-labware-template.py")
    spec = importlib.util.spec_from_file_location("fdt_generate_labware_template", script_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load generator helpers from {}".format(script_path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def find_labware_root(load_name, helpers):
    root_name = helpers.to_upper_snake(load_name)
    for obj in bpy.context.scene.objects:
        if obj.get("fdt_load_name") == load_name:
            return obj
    return bpy.data.objects.get(root_name)


def find_or_create_child(parent, name, helpers):
    for child in parent.children:
        if child.name == name:
            return child
    child = helpers.create_empty(name, (0, 0, 0), "PLAIN_AXES", 0.012)
    child.parent = parent
    return child


def remove_managed_helper_groups(helpers_root):
    deleted = []
    for child in list(helpers_root.children):
        if child.name in MANAGED_HELPER_GROUPS:
            deleted.append(child.name)
            remove_object_tree(child)
    return deleted


def remove_object_tree(obj):
    for child in list(obj.children):
        remove_object_tree(child)
    bpy.data.objects.remove(obj, do_unlink=True)


def mesh_fingerprints_under(root, child_name):
    child = next((candidate for candidate in root.children if candidate.name == child_name), None)
    if child is None:
        return []
    fingerprints = []
    for obj in walk_children(child):
        if obj.type != "MESH" or obj.data is None:
            continue
        fingerprints.append((
            obj.name,
            obj.data.name,
            len(obj.data.vertices),
            len(obj.data.edges),
            len(obj.data.polygons),
            tuple(slot.material.name if slot.material else "" for slot in obj.material_slots),
        ))
    return sorted(fingerprints)


def walk_children(obj):
    for child in obj.children:
        yield child
        yield from walk_children(child)


if __name__ == "__main__":
    main()
