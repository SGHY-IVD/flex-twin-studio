"""Run as blender -b <studio.blend> -P lab08/native/verify.py after saving."""
from pathlib import Path
import json
import bpy

p = Path(__file__).with_name('verification.json')
result = json.loads(p.read_text())
scene = bpy.context.scene
assert scene.render.engine == 'CYCLES'
assert scene.camera and scene.camera.data.type == 'PERSP'
assert scene.render.filepath == '//Flex_Lab_Product_R08.jpg'
assert len(scene.objects) == result['objects']
assert len(bpy.data.actions) >= 2
assert len(result['placements']) == 8
assert len(result['pbr_materials_R08']) >= 6
assert not result['unpacked']
assert all(mode == 'Non-Color' for mode in result['pbr_data_textures'].values())
assert all(scene.objects[x['root']].parent.name == x['parent'] for x in result['placements'])
root = next(r for r in result['placements'] if 'deep_well_adapter' in r['catalog_id'])
parents = [scene.objects[root['root']]]
while parents[-1].parent:
    parents.append(parents[-1].parent)
assert any(x.name == 'SHAKER_PLATFORM' for x in parents)
assert len([o for o in scene.objects if o.type == 'LIGHT' and o.get('r08_rig_part') in ('room','chamber')]) == 7
assert len([o for o in scene.objects if o.type == 'LIGHT' and o.get('r08_rig_part') == 'photograph']) == 1
cavity_materials = [m for m in bpy.data.materials if m.get('R08CavityAmbientVisibility')]
if cavity_materials:
    assert 'R08_Cavity_AO_linear' in bpy.data.images
    assert bpy.data.images['R08_Cavity_AO_linear'].colorspace_settings.name == 'Non-Color'
    for m in cavity_materials:
        nt = m.node_tree
        ao = [n for n in nt.nodes if n.type == 'TEX_IMAGE' and n.image and n.image.name == 'R08_Cavity_AO_linear']
        assert ao, m.name
    result['portable_cavity_ao_materials'] = [m.name for m in cavity_materials]
result['reopened_in_blender'] = bpy.app.version_string
result['nla_actions'] = list(bpy.data.actions.keys())
result['indirect_and_reflection_probes_connected_to_native_shader'] = False
p.write_text(json.dumps(result, indent=2))
print('R08_BLEND_REOPEN_OK', scene.name, result['objects'], 'objects', len(result['pbr_materials_R08']), 'R08 materials')
