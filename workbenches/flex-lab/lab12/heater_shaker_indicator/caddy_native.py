"""Transfer the tray photo revision to the existing editable R5 Blender file.

Run in Blender with the R5 master open. The companion reconstruction module
checks the resulting native positions, UVs, split normals, shape keys, actions
and material bindings against the final GLB.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'heater_shaker_master' / 'Sources'))
import restore_native as native
sys.path.insert(0, str(HERE.parent/'deck_fit'))
from interface import registered_metadata


def restore(source, target, output):
    before = native.glb(source)
    after = native.glb(target)
    a,raw = before
    b,buf = after
    names = [n['name'] for n in a['nodes']]
    optional = 'CADDY_DECK_SCREW_POSX_OPTIONAL'
    if names+[optional] != [n['name'] for n in b['nodes']]:
        raise ValueError('Native scene object identities changed')
    for key in ('materials','samplers','textures','extensions'):
        if a[key] != b[key]:
            raise ValueError('Appearance table changed: '+key)
    permitted = {f'CADDY_{k}_{i:02d}_MESH' for k in
                 ('STANDOFF','STANDOFF_FOOT','FRAME_SCREW','FRAME_SOCKET') for i in (3,4)}
    moved, rebuilt = [], []
    mount_names={n['name'] for n in b['nodes'] if n.get('extras',{}).get('fdt_role')=='mounting_axis'}
    for old,n in zip(a['nodes'],b['nodes'][:-1],strict=True):
        obj = bpy.data.objects[n['name']]
        if 'extras' in old:
            meta = registered_metadata(old)
            if meta != old['extras']:
                if meta != n.get('extras'):
                    raise ValueError('Unexpected installation metadata: '+obj.name)
                obj['flex_node_metadata']=json.dumps(meta,ensure_ascii=False)
                for key,val in meta.items():
                    obj[key]=val
                old=dict(old,extras=meta)
        if n['name']=='CADDY':
            if n['children']!=old['children']+[len(a['nodes'])]:
                raise ValueError('Unexpected carrier hardware parent')
        elif n['name']=='STATUS_LED_CENTER_ANCHOR' and old!=n:
            meta_old=old['extras'];meta_new=n['extras']
            if {k:v for k,v in meta_old.items() if k!='fdt_position_mm'} != {k:v for k,v in meta_new.items() if k!='fdt_position_mm'}:
                raise ValueError('Unexpected changes to the indicator anchor metadata')
            xyz=np.asarray(n['translation'])
            if not np.allclose(xyz[[0,2]],np.asarray(old['translation'])[[0,2]],atol=1e-8) or not np.isclose(xyz[1],.00965,atol=1e-8):
                raise ValueError('Incorrect indicator reference height')
            obj.location=tuple(native.blender_vectors(xyz[None,:])[0])
            obj['flex_original_transform']=json.dumps({'translation':xyz.tolist()})
            obj['flex_node_metadata']=json.dumps(meta_new,ensure_ascii=False)
            obj['fdt_position_mm']=meta_new['fdt_position_mm']
        elif obj.name in mount_names:
            tx=np.array(n['translation'])
            obj.location=tuple(native.blender_vectors(tx[None,:])[0])
            spec=json.loads(obj['flex_original_transform'])
            spec['translation']=tx.tolist()
            obj['flex_original_transform']=json.dumps(spec)
            obj['flex_node_metadata']=json.dumps(n['extras'],ensure_ascii=False)
            for k,v in n['extras'].items():
                obj[k]=v
        elif old != n:
            if obj.name not in permitted or {k:v for k,v in old.items() if k!='translation'} != {k:v for k,v in n.items() if k!='translation'}:
                raise ValueError('Unexpected native transform change: '+obj.name)
            tx = np.array(n['translation'])
            obj.location = tuple(native.blender_vectors(tx[None,:])[0])
            spec = json.loads(obj['flex_original_transform'])
            spec['translation'] = tx.tolist()
            obj['flex_original_transform'] = json.dumps(spec)
            moved.append(obj.name)
        if 'mesh' not in n:
            continue
        src = a['meshes'][old['mesh']]
        dst = b['meshes'][n['mesh']]
        appearance = lambda m: [(p.get('material'),p.get('extensions')) for p in m['primitives']]
        if appearance(src) != appearance(dst):
            raise ValueError('Unexpected material slot changes on '+obj.name)
        if native.mesh_signature(a,raw,src) != native.mesh_signature(b,buf,dst):
            native.make_editable_mesh(obj,dst,b,buf)
            rebuilt.append(obj.name)
    extra = b['nodes'][-1]
    source_obj = bpy.data.objects['CADDY_DECK_SOCKET_HEADS_R12']
    added = source_obj.copy()
    added.data = source_obj.data.copy()
    added.name=optional
    added.data.name=optional
    source_obj.users_collection[0].objects.link(added)
    added.parent=bpy.data.objects['CADDY']
    added.location=(0,0,0)
    added['flex_node_order']=len(b['nodes'])-1
    added['flex_node_metadata']=json.dumps(extra.get('extras',{}))
    added['flex_export_mesh_name']=b['meshes'][extra['mesh']]['name']
    for k in ['basis','fdt_role']:
        if k in added:del added[k]
    for k,v in extra.get('extras',{}).items():
        added[k]=v
    native.make_editable_mesh(added,b['meshes'][extra['mesh']],b,buf)
    rebuilt.append(optional)
    native.check_appearances(b,buf)
    if set(moved) != permitted:
        raise ValueError('Incomplete post relocation')
    if native.update_actions(before,after):
        raise ValueError('Unexpected revisions to the module action curves')
    scene=bpy.context.scene
    contract=json.loads(scene['flex_scene_contract'])
    contract['asset']=b['asset']
    contract['scene']={k:v for k,v in b['scenes'][b['scene']].items() if k!='nodes'}
    scene['flex_scene_contract']=json.dumps(contract,ensure_ascii=False)
    lib, = bpy.data.libraries
    linked=Path(bpy.path.abspath(lib.filepath))
    output.parent.mkdir(parents=True,exist_ok=True)
    targetlib=output.parent/linked.name
    if not targetlib.exists():
        shutil.copyfile(linked,targetlib)
    if hashlib.sha256(linked.read_bytes()).digest()!=hashlib.sha256(targetlib.read_bytes()).digest():
        raise ValueError('Mismatched linked material library')
    lib.filepath='//'+linked.name
    bpy.context.view_layer.update()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(output.resolve()),compress=True,relative_remap=False)
    return {'relocated':moved,'rebuilt':rebuilt}


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--baseline',type=Path,required=True)
    cli.add_argument('--target',type=Path,required=True)
    cli.add_argument('--out',type=Path,required=True)
    cli.add_argument('--report',type=Path)
    args=cli.parse_args(sys.argv[sys.argv.index('--')+1:])
    result=restore(args.baseline,args.target,args.out)
    if args.report: args.report.write_text(json.dumps(result,indent=2)+'\n')
    print(result)
