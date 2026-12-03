"""Seed an editable master once. Build both web meshes from that master."""
import json
import struct
import sys
from pathlib import Path

import bpy

HOME = Path(__file__).resolve().parents[1]
TILES = ("Flex_Wide_Tile_Col1", "Flex_Short_Tile_Col2", "Flex_Wide_Tile_Col3")
COVER = "Flex_A1_Expansion_Cover"


def gltf_header(path):
    data = path.read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + size])


def link_finishes(master):
    library = master.with_name("Flex_Deck_Finishes.blend")
    local = {m.name: m for m in bpy.data.materials if m.use_nodes}
    if not library.exists():
        bpy.data.libraries.write(str(library), set(local.values()), fake_user=True, compress=True)
    with bpy.data.libraries.load(str(library), link=True) as (available, output):
        output.materials = sorted(local.keys() & set(available.materials))
    for material in output.materials:
        old = local[material.name]
        old.user_remap(material)
        bpy.data.materials.remove(old)


def bootstrap(name, master, seed_dir):
    if master.exists():
        raise FileExistsError(master)
    seed = seed_dir / (name + ".glb")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(seed), import_pack_images=True, merge_vertices=True)
    header = gltf_header(seed)
    root = bpy.data.objects[header["nodes"][header["scenes"][0]["nodes"][0]]["name"]]
    root["fdt_visual_model_key"] = name
    root["fdt_visual_model_version"] = 1
    root["fdt_authoring_status"] = "visual-review"  # Original seed state; release approval lives in stage-assets.json.
    if name in TILES:
        link_finishes(master)
        chassis = bpy.data.objects["STANDARD_CHASSIS_MESH"]
        chassis["deckInterface"] = header["asset"]["extras"]["deckInterface"]
    else:
        # Keep the legacy screw visibility node, with two instances of the common fastener.
        old = bpy.data.objects["A1_COVER_SCREWS"]
        mesh = old.data
        parent = old.parent
        bpy.data.objects.remove(old, do_unlink=True)
        group = bpy.data.objects.new("A1_COVER_SCREWS", None)
        bpy.context.collection.objects.link(group)
        group.parent = parent
        profile = json.loads((HOME.parent / "frame_alignment/measured-profiles.json").read_text())
        sys.path.insert(0, str(HOME.parent / "caddies"))
        from deck_mount import BEARING
        for side, (x, z) in zip(("LEFT", "RIGHT"), profile["capScrewCentresXZ"]):
            bolt = bpy.data.objects.new("DECK_INSTALL_SCREW_" + side, mesh)
            bpy.context.collection.objects.link(bolt)
            bolt.parent = group
            y = max(v.co.z for v in bpy.data.objects["A1_COVER_SHEET"].data.vertices)
            bolt.location = (x / 1000, -z / 1000, y - BEARING / 1000)
        refresh_fasteners()
    bpy.ops.file.pack_all()
    master.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(master), compress=True, relative_remap=True)


def refresh_fasteners():
    source = HOME.parent / "caddies/Flex_Deck_Socket_Head.glb"
    bpy.ops.import_scene.gltf(filepath=str(source), merge_vertices=True)
    bolt = bpy.data.objects["Flex_Deck_Socket_Head"]
    data = bolt.data
    for obj in bpy.context.scene.objects:
        if obj.name.startswith("DECK_INSTALL_SCREW_"):
            steel = obj.data.materials[0]
            data.materials[0] = steel
            obj.data = data
    bpy.data.objects.remove(bolt, do_unlink=True)


def reduce_detail():
    # Plate stock, U seats, the printed cover and its bores retain their native geometry.
    meshes = {}
    for obj in bpy.context.scene.objects:
        if obj.type == "MESH":
            meshes.setdefault(obj.data, []).append(obj)
    for mesh, instances in meshes.items():
        obj = instances[0]
        if obj.name.startswith("DECK_INSTALL_SCREW") or obj.name == "A1_COVER_SCREWS":
            ratio = .32
        elif obj.name in ("STANDARD_BLUE_SPRING_CLIP_MESH", "STANDARD_PASSIVE_CLIPS_MESH"):
            ratio = .62
        else:
            continue
        # XY/Z extents, hole profile and open socket depth are checked after export.
        mod = obj.modifiers.new("Display detail", "DECIMATE")
        mod.ratio = ratio
        deps = bpy.context.evaluated_depsgraph_get()
        simplified = bpy.data.meshes.new_from_object(obj.evaluated_get(deps), preserve_all_data_layers=True, depsgraph=deps)
        obj.modifiers.remove(mod)
        for inst in instances:
            inst.data = simplified


def export(name, master, destination):
    bpy.ops.wm.open_mainfile(filepath=str(master))
    bpy.context.preferences.addons["io_scene_gltf2"].preferences.KHR_materials_variants_ui = True
    refresh_fasteners()
    for level in (0, 1):
        if level:
            reduce_detail()
        out = destination / f"{name}_LOD{level}.glb"
        bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB", export_yup=True,
                                  export_extras=True, export_animations=False,
                                  export_unused_textures=False, export_all_vertex_colors=False)


if __name__ == "__main__":
    command, *args = sys.argv[sys.argv.index("--") + 1:]
    dest = Path(args[0]).resolve() if args else HOME / "GLB"
    dest.mkdir(parents=True, exist_ok=True)
    for name in (*TILES, COVER):
        master = HOME / "Blender" / (name + ".blend")
        if command == "bootstrap":
            if not args:
                raise ValueError("bootstrap requires the original single-LOD input directory")
            bootstrap(name, master, dest)
        elif command == "export":
            export(name, master, dest)
        else:
            raise ValueError(command)
