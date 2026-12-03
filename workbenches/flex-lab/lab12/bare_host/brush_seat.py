"""Apply the shared ordinary-tile brush to the top of CAD part 415-00388 in the Blender master."""
from pathlib import Path
import json
import struct
import tempfile
import bpy

ROOT=Path(__file__).resolve().parents[1]
src=(ROOT/'deck_fit/GLB/Flex_Short_Tile_Col2.glb').read_bytes()
size=struct.unpack_from('<I',src,12)[0]
doc=json.loads(src[20:20+size])
material=next(m for m in doc['materials'] if m['name']=='MAT_FLEX_BRUSHED_METAL_INSERT')
obj=bpy.data.objects['R124_DECK_UNDERFRAME']
mesh=obj.data
mat=bpy.data.materials.get(material['name']) or bpy.data.materials.new(material['name'])
mat.use_nodes=True
mat['fdt_material_token']=material['extras']['fdt_material_token']
nodes=mat.node_tree.nodes;nodes.clear()
link=mat.node_tree.links.new
shader=nodes.new('ShaderNodeBsdfPrincipled')
link(shader.outputs['BSDF'],nodes.new('ShaderNodeOutputMaterial').inputs['Surface'])
next(s for s in shader.inputs if s.name.startswith('Anisotropic') and 'Rotation' not in s.name).default_value=material['extensions']['KHR_materials_anisotropy']['anisotropyStrength']
uv=mesh.uv_layers.get('DeckBrush') or mesh.uv_layers.new(name='DeckBrush')
coords=nodes.new('ShaderNodeUVMap');coords.uv_map=uv.name
with tempfile.TemporaryDirectory() as temp:
    for key in ('baseColorTexture','metallicRoughnessTexture'):
        texture=doc['textures'][material['pbrMetallicRoughness'][key]['index']]
        img=doc['images'][texture['source']];view=doc['bufferViews'][img['bufferView']]
        start=28+size+view.get('byteOffset',0)
        path=Path(temp)/(img['name']+'.png');path.write_bytes(src[start:start+view['byteLength']])
        image=bpy.data.images.get(img['name']) or bpy.data.images.load(str(path))
        image.name=img['name']
        source=nodes.new('ShaderNodeTexImage');source.image=image
        link(coords.outputs['UV'],source.inputs['Vector'])
        if key=='baseColorTexture':link(source.outputs['Color'],shader.inputs['Base Color'])
        else:
            image.colorspace_settings.name='Non-Color'
            channels=nodes.new('ShaderNodeSeparateColor');link(source.outputs['Color'],channels.inputs['Color'])
            link(channels.outputs['Green'],shader.inputs['Roughness'])
            link(channels.outputs['Blue'],shader.inputs['Metallic'])
        image.pack()
idx=mesh.materials.find(mat.name)
if idx<0:
    idx=len(mesh.materials);mesh.materials.append(mat)
faces=[p for p in mesh.polygons if p.normal.z>.99999 and all(abs(mesh.vertices[v].co.z+.0062)<1e-6 for v in p.vertices)]
assert faces
for f in faces:
    f.material_index=idx
    for i in f.loop_indices:
        v=mesh.vertices[mesh.loops[i].vertex_index].co
        uv.data[i].uv=(v.x/.03958,-v.y/.03958)
slots=json.loads(mesh.get('host_material_slots','{}'));slots[mat.name]='flex.metal.brushed_insert'
mesh['host_material_slots']=json.dumps(slots)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath,compress=True)
print('Top sheet polygons:',len(faces))
