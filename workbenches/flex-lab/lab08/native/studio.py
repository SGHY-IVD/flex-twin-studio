"""Rebuild the native product studio from the exact GLBs and assembled web pose, then render with Cycles.

Run from the project directory after pack/build.py:
    blender -b -t 4 -P lab08/native/studio.py
"""
from collections import Counter
from pathlib import Path
import hashlib
import json
import math
import os
import sys
import subprocess
import tempfile

import bpy
from mathutils import Matrix, Vector
import numpy as np

R08 = Path(__file__).resolve().parents[1]
OUTPUT = R08 / 'output'
MODELS = Path(os.getenv('FLEX08_MODELS', R08 / 'patched' / 'models'))
sys.path.insert(0, str(R08 / 'lighting'))
import rig


def transform(values):
    basis = Matrix.Rotation(math.pi / 2, 4, 'X')
    gltf_matrix = Matrix([values[i:i + 4] for i in (0, 4, 8, 12)]).transposed()
    return basis @ gltf_matrix @ basis.inverted()


def import_glb(path):
    previous = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path), import_pack_images=True)
    return set(bpy.data.objects).difference(previous)


def parent_at_world(obj, parent, world):
    obj.parent = parent
    obj.matrix_world = world


def group(name, objs, parent):
    collection = bpy.data.collections.new(name)
    parent.children.link(collection)
    for obj in objs:
        for previous in list(obj.users_collection):
            previous.objects.unlink(obj)
        collection.objects.link(obj)
    return collection


def open_model():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    pose_file = Path(__file__).with_name('initial-pose.json')
    pose = json.loads(pose_file.read_text())
    room_objects = import_glb(MODELS / 'room.glb')
    room = group('Laboratory', room_objects, scene.collection)
    host = bpy.data.objects['FLEX_LAB_DEVICE']
    host.matrix_world = transform(pose['anchors']['device'])
    bpy.context.view_layer.update()
    shell = set(host.children_recursive) | {host}
    group('Flex | machine and built-in deck', shell, room)
    assemblies = bpy.data.collections.new('Flex | field-installed equipment')
    room.children.link(assemblies)
    for name in pose['hidden']:
        obj = bpy.data.objects.get(name)
        if not obj and name.startswith('R07_AUX_'):
            # Assembly generates these optional extension tiles at runtime.
            continue
        if not obj:
            raise KeyError(name)
        for part in [obj, *obj.children_recursive]:
            part.hide_render = True
            part.hide_viewport = True
    placements = []
    shaker_surface = None
    for asset in pose['additions']:
        asset_id = asset['id']
        objects = import_glb(MODELS / (asset_id + '.glb'))
        roots = [obj for obj in objects if obj.parent is None]
        anchor = host
        if asset_id == 'R04/shaker/opentrons_96_deep_well_adapter':
            assert shaker_surface is not None
            anchor = shaker_surface
        expected = transform(asset['matrix'])
        for obj in roots:
            obj['r08_catalog_id'] = asset_id
            pose_matrix = expected @ obj.matrix_world
            parent_at_world(obj, anchor, pose_matrix)
            bpy.context.view_layer.update()
            error = max(abs(a - b) for row_a, row_b in zip(obj.matrix_world, pose_matrix) for a, b in zip(row_a, row_b))
            if error > 3e-6:
                raise RuntimeError(f'Assembly transform mismatch for {obj.name}: {error}')
            placements.append({'root': obj.name, 'parent': anchor.name, 'world_matrix_max_error': error, 'catalog_id': asset_id})
        group(asset_id.split('/')[-1], objects, assemblies)
        if asset_id == 'R03/modules/flex_heater_shaker_module_v1_left':
            shaker_surface = next(o for o in objects if o.get('fdt_role') == 'labware_placement_origin')
    # A compound GLB and a field-installed part can embed the same PBR image.
    # Reuse exactly identical packed payloads only if their color-space interpretation also agrees.
    shared_images = {}
    for image in list(bpy.data.images):
        packed = image.packed_file
        if packed:
            key = (hashlib.sha256(packed.data).hexdigest(), image.colorspace_settings.name)
            original = shared_images.get(key)
            if original:
                image.user_remap(original)
                bpy.data.images.remove(image)
            else:
                shared_images[key] = image
    return scene, placements


def studio(scene):
    rig.install(scene)
    lights = [o for o in scene.objects if o.type == 'LIGHT' and o.get('r08_rig_part')]
    group('Studio | practical light sources', lights, scene.collection)
    # Photograph from normal standing height, keeping the optical plane level enough to read the deck.
    bounce = rig.area(scene, 'Studio | vertical reflection strip', (-1.56, -1.42, 1.22), (.48, .97, 1.36),
                      (.15, 1.12), (1, .965, .90), 6, 'photograph')
    group('Studio | photographic strip', [bounce], scene.collection)
    data = bpy.data.cameras.new('Product camera | 50 mm')
    camera = bpy.data.objects.new('Camera | Flex and laboratory', data)
    scene.collection.objects.link(camera)
    camera.location = (2.21, -1.23, 1.78)
    target = Vector((.64, 1.29, 1.355))
    camera.rotation_euler = (target - camera.location).to_track_quat('-Z', 'Y').to_euler()
    data.lens = 50
    data.clip_start = .03
    data.dof.use_dof = True
    data.dof.focus_distance = (Vector((.63, 1.20, 1.39)) - camera.location).length
    data.dof.aperture_fstop = 6.3
    scene.camera = camera
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = float(os.getenv('EXPOSURE', '-1.12'))
    scene.cycles.samples = int(os.getenv('SAMPLES', '34'))
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = .025
    scene.cycles.use_denoising = False
    # Let camera rays traverse the closed front glazing and the tips' multiple interfaces.
    scene.cycles.max_bounces = 12
    scene.cycles.transmission_bounces = 10
    scene.cycles.transparent_max_bounces = 10
    scene.render.threads = int(os.getenv('THREADS', '4'))
    scene.render.resolution_x = int(os.getenv('WIDTH', '1440'))
    scene.render.resolution_y = round(scene.render.resolution_x * .63)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.quality = 95
    scene.render.film_transparent = False
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.region_3d.view_perspective = 'CAMERA'
            area.spaces.active.overlay.show_overlays = False
            area.spaces.active.shading.type = 'SOLID'
            area.spaces.active.shading.color_type = 'MATERIAL'
    return len(lights)


def main():
    OUTPUT.mkdir(exist_ok=True)
    draft = os.getenv('DRAFT') == '1'
    if draft and not os.getenv('FLEX08_MODELS'):
        scene, placements = bpy.context.scene, []
    else:
        scene, placements = open_model()
    light_count = studio(scene)
    scene.render.filepath = str(OUTPUT / ('draft.jpg' if draft else 'Flex_Lab_Product_R08.jpg'))
    if not draft:
        scene['r08_appearance'] = 'Cycles path tracing under four ceiling panels, window, and two chamber lights. Shared portable PBR maps. Runtime irradiance and reflection maps are excluded from native shading.'
        scene['r08_length_unit'] = 'metre'
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.file.pack_all()
        final_photo = scene.render.filepath
        scene.render.filepath = '//Flex_Lab_Product_R08.jpg'
        bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT / 'Flex_Lab_Studio_R08.blend'), compress=True, relative_remap=False)
        scene.render.filepath = final_photo
        images = [i for i in bpy.data.images if i.type == 'IMAGE']
        checks = {
            'native_file': 'Flex_Lab_Studio_R08.blend', 'engine': scene.render.engine,
            'objects': len(scene.objects), 'actions': len(bpy.data.actions), 'lights': light_count,
            'images': len(images), 'unpacked': [i.name for i in images if not i.packed_file],
            'photographic_light_count': sum(o.get('r08_rig_part') == 'photograph' for o in scene.objects),
            'pbr_materials_R08': [m.name for m in bpy.data.materials if m.get('pbrFinishRevision') == 'R08'],
            'pbr_data_textures': {i.name: i.colorspace_settings.name for i in images if i.name.startswith('R08_')},
            'placements': placements, 'roles': dict(Counter(o.get('fdt_role', '') for o in scene.objects if o.get('fdt_role'))),
            'render_samples': scene.cycles.samples, 'width': scene.render.resolution_x, 'height': scene.render.resolution_y,
        }
        Path(__file__).with_name('verification.json').write_text(json.dumps(checks, indent=2))
    if os.getenv('SAVE_ONLY') == '1':
        return
    if os.getenv('OIDN_PYTHON'):
        render_external_oidn(scene)
    else:
        bpy.ops.render.render(write_still=True)


def render_external_oidn(scene):
    # Store linear RGB, albedo and normal guides, denoise outside Blender (also works in builds without OIDN),
    # then send the result through the exact originating camera's Blender/AgX display transform.
    final = scene.render.filepath
    with tempfile.TemporaryDirectory(prefix='flex-studio-') as work:
        work = Path(work)
        scene.view_layers[0].cycles.denoising_store_passes = True
        scene.use_nodes = True
        graph = scene.node_tree
        rl = graph.nodes.new('CompositorNodeRLayers')
        fs = graph.nodes.new('CompositorNodeOutputFile')
        fs.base_path = str(work)
        fs.format.file_format = 'OPEN_EXR'
        fs.format.color_mode = 'RGB'
        fs.format.color_depth = '32'
        fs.file_slots.clear()
        for channel, slot in (('Image','color'),('Denoising Albedo','albedo'),('Denoising Normal','normal')):
            fs.file_slots.new(slot)
            graph.links.new(rl.outputs[channel], fs.inputs[slot])
        bpy.ops.render.render(write_still=False)
        for name in ['color','albedo','normal']:
            path = next(work.glob(name + '*.exr'))
            image = bpy.data.images.load(str(path), check_existing=False)
            width, height = image.size[:]
            buf = np.empty(width * height * 4, dtype=np.float32)
            image.pixels.foreach_get(buf)
            rgba = buf.reshape(height, width, 4)
            np.save(work / (name + '.npy'), np.ascontiguousarray(rgba[..., :3]))
            bpy.data.images.remove(image)
        subprocess.run([os.environ['OIDN_PYTHON'], str(Path(__file__).with_name('denoise.py')), str(work)], check=True)
        rgb = np.load(work / 'result.npy')
        image = bpy.data.images.new('Final product photograph', width, height, alpha=True, float_buffer=True)
        out = np.ones((height, width, 4), dtype=np.float32)
        out[..., :3] = rgb
        image.pixels.foreach_set(out.reshape(-1))
        scene.render.image_settings.file_format = 'JPEG'
        scene.render.image_settings.quality = 96
        image.save_render(final, scene=scene)
        print('R08 saved photograph', final)


if __name__ == '__main__':
    main()
