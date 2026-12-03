"""Bootstrap an editable host once, or rebuild two GLBs from the .blend in memory."""
import argparse
import json
import math
from pathlib import Path
import re
import struct
import sys

import bpy
import bmesh


def header(path):
    data=path.read_bytes()
    return json.loads(data[20:20+struct.unpack_from('<I',data,12)[0]])


def bootstrap(seed, master):
    if master.exists():raise FileExistsError(master)
    doc=header(seed)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(seed.resolve()),import_pack_images=True,merge_vertices=True)
    # Preserve the authoring slot independently of Blender's exported primitive order.
    for n in doc['nodes']:
        if 'mesh' not in n:continue
        src=doc['meshes'][n['mesh']]
        slots={}
        for p in src['primitives']:
            name=doc['materials'][p['material']]['name']
            slot=p.get('extras',{}).get('fdt_material_slot')
            if slot:
                if name in slots and slots[name]!=slot:raise ValueError((name,slot))
                slots[name]=slot
        bpy.data.objects[n['name']].data['host_material_slots']=json.dumps(slots)
    bpy.context.scene.frame_set(0)
    bpy.ops.file.pack_all()
    master.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(master.resolve()),compress=True)


def separate_deck_edge(obj):
    """Keep the engineered deck clearance exact while decimating the surrounding shell."""
    if 'deck_perimeter' not in obj.data.attributes:
        return None
    edge=obj.data.copy()
    for mesh,keep_edge in [(edge,True),(obj.data,False)]:
        bm=bmesh.new()
        bm.from_mesh(mesh)
        tag=bm.faces.layers.int['deck_perimeter']
        remove=[f for f in bm.faces if bool(f[tag])!=keep_edge]
        bmesh.ops.delete(bm,geom=remove,context='FACES')
        bm.to_mesh(mesh)
        bm.free()
    return edge


def reduce_meshes():
    # Door panes, paint boundaries, registration surfaces and individual
    # hinge origins are immutable. Work on unique datablocks to retain instancing.
    seen=set()
    for obj in list(bpy.context.scene.objects):
        if obj.type!='MESH' or obj.data in seen:continue
        mesh=obj.data;seen.add(mesh)
        if 'DOOR_CLEAR_PC' in obj.name or 'WINDOW' in obj.name or 'TRANSPARENT' in obj.name:continue
        original_users=[o for o in bpy.context.scene.objects if o.type=='MESH' and o.data==mesh]
        edge=separate_deck_edge(obj) if obj.name=='FLEX_BODY_MESH' else None
        def modifier(kind):
            mod=obj.modifiers.new(kind,'DECIMATE');mod.decimate_type=kind
            return mod
        flat=modifier('DISSOLVE')
        flat.angle_limit=math.radians(.12)
        flat.delimit={'MATERIAL','NORMAL','UV','SHARP','SEAM'}
        if obj.name!='R124_DECK_UNDERFRAME':
            ratios={'FLEX_BODY_MESH':.77,'R12_FLEX_FOOT':.65,'CARRIAGE_X':.78,'R12_ROOF_HINGE':.74,'R12_MIDDLE_HINGE':.74}
            ratio=next((v for k,v in ratios.items() if obj.name.startswith(k)),None)
            if ratio:
                # Protect decals, sockets, contacts, emitters, and the display.
                trim=modifier('COLLAPSE');trim.ratio=ratio
                protect=set()
                for face in mesh.polygons:
                    mat=mesh.materials[face.material_index]
                    if mat and any(s in mat.name.upper() for s in ('PRINT','INK','SCREEN','DISPLAY','CONTACT','CONNECTOR','LED','LENS')):
                        protect.update(face.vertices)
                if protect:
                    group=obj.vertex_groups.new(name='Protected detail')
                    group.add(list(protect),1.,'REPLACE')
                    trim.vertex_group=group.name
                    trim.vertex_group_factor=1000
                    trim.invert_vertex_group=True
        deps=bpy.context.evaluated_depsgraph_get()
        baked=bpy.data.meshes.new_from_object(obj.evaluated_get(deps),preserve_all_data_layers=True,depsgraph=deps)
        obj.modifiers.clear()
        if edge is not None:
            combined=bmesh.new()
            combined.from_mesh(baked)
            combined.from_mesh(edge)
            combined.to_mesh(baked)
            combined.free()
            bpy.data.meshes.remove(edge)
        if 'host_material_slots' in mesh:baked['host_material_slots']=mesh['host_material_slots']
        for instance in original_users:instance.data=baked
        seen.add(baked)


def export(master,dest):
    bpy.ops.wm.open_mainfile(filepath=str(master.resolve()))
    for lod in (0,1):
        if lod:reduce_meshes()
        bpy.ops.export_scene.gltf(filepath=str((dest/f'Flex_Bare_Host_LOD{lod}.glb').resolve()),
            export_format='GLB',export_extras=True,export_yup=True,
            export_animations=True,export_animation_mode='ACTIONS',export_force_sampling=False,
            export_attributes=False,export_vertex_color='MATERIAL',export_all_vertex_colors=False)


if __name__=='__main__':
    cmd,first,second=sys.argv[sys.argv.index('--')+1:]
    if cmd=='bootstrap':bootstrap(Path(first),Path(second))
    elif cmd=='export':export(Path(first),Path(second))
    else:raise ValueError(cmd)
