"""Preserve an authored Heater-Shaker scene while transferring changed geometry and actions from a matching LOD0."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil
import struct
import sys

import bpy
import numpy as np


def glb(path):
    raw=path.read_bytes()
    tag,version,total,js_len,js_tag=struct.unpack_from('<4sIII4s',raw)
    if (tag,version,total,js_tag)!=(b'glTF',2,len(raw),b'JSON'):
        raise ValueError('Invalid GLB header')
    bin_len,bin_tag=struct.unpack_from('<I4s',raw,20+js_len)
    if bin_tag!=b'BIN\0' or bin_len+js_len+28!=total:
        raise ValueError('Invalid GLB binary chunk')
    return json.loads(raw[20:20+js_len]),raw[28+js_len:]


def array(doc,raw,i):
    a=doc['accessors'][i]
    v=doc['bufferViews'][a['bufferView']]
    dt=np.dtype({5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']])
    w={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
    return np.ndarray((a['count'],w),dtype=dt,buffer=raw,
                      offset=v.get('byteOffset',0)+a.get('byteOffset',0),
                      strides=(v.get('byteStride',dt.itemsize*w),dt.itemsize))


def blender_vectors(x):
    return np.stack((x[:,0],-x[:,2],x[:,1]),axis=1).astype('<f4')


def gltf_vectors(x):
    return np.stack((x[:,0],x[:,2],-x[:,1]),axis=1).astype('<f4')


def field(items,key,width,dtype='<f4'):
    out=np.empty(len(items)*width,dtype=dtype)
    items.foreach_get(key,out)
    return out.reshape(-1,width)


def digest(*arrays):
    h=sha256()
    for a in arrays:
        h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()


def mesh_signature(doc,data,mesh):
    def sig(i):
        a=array(doc,data,i)
        return [a.dtype.str,a.shape,digest(a)]
    parts=[]
    for p in mesh['primitives']:
        parts.append([sig(p['indices']),{k:sig(v) for k,v in p['attributes'].items()},
                      [{k:sig(v) for k,v in t.items()} for t in p.get('targets',[])]])
    return parts


def make_editable_mesh(obj,target,doc,data):
    """Recreate native point, loop, UV, ink, split-normal, shape-key and material-slot data."""
    previous=obj.data
    if previous.users!=1:
        raise ValueError('Expected independent changed mesh '+obj.name)
    primitives=target['primitives']
    if len(primitives)!=len(previous.materials):
        raise ValueError('Changed native material slot layout on '+obj.name)
    attrs=json.loads(previous['flex_parts'])
    if any(a['channels']!=sorted(p['attributes']) for a,p in zip(attrs,primitives)):
        raise ValueError('Unexpected vertex attribute layout on '+obj.name)
    names=target.get('extras',{}).get('targetNames',[])
    keys={name:[] for name in names}
    dn={name:[] for name in names}
    positions,normals,triangles,slots,colors=[],[],[],[],[]
    uv=[[],[]]
    offset=0
    for i,p in enumerate(primitives):
        streams={k:array(doc,data,v) for k,v in p['attributes'].items()}
        pos=blender_vectors(streams['POSITION'])
        index=array(doc,data,p['indices']).reshape(-1,3).astype('i4')
        positions.append(pos)
        normals.append(blender_vectors(streams['NORMAL']))
        triangles.append(index+offset)
        offset+=len(pos)
        slots.extend([i]*len(index))
        for j in (0,1):
            u=streams.get('TEXCOORD_'+str(j),np.zeros((len(pos),2),dtype='<f4'))[index.ravel()].copy()
            u[:,1]=1-u[:,1]
            uv[j].append(u)
        rgb=streams.get('COLOR_0',np.ones((len(pos),3),dtype='<f4'))[:,:3]
        colors.append(np.c_[rgb,np.ones(len(rgb))][index.ravel()])
        for name,t in zip(names,p.get('targets',[]),strict=True):
            keys[name].append(blender_vectors(array(doc,data,t['POSITION'])))
            if 'NORMAL' in t:
                dn[name].append(blender_vectors(array(doc,data,t['NORMAL'])))
    xyz=np.concatenate(positions)
    tri=np.concatenate(triangles)
    n=np.concatenate(normals)
    original_name=previous.name
    mesh=bpy.data.meshes.new(original_name+' / restored')
    for mat in previous.materials:
        mesh.materials.append(mat)
    for k,v in previous.items():
        mesh[k]=v
    mesh['flex_mesh_metadata']=json.dumps({k:v for k,v in target.items() if k not in ('primitives','name','weights')})
    mesh.from_pydata(xyz.tolist(),[],tri.tolist(),shade_flat=False)
    mesh.polygons.foreach_set('material_index',np.asarray(slots,dtype='<i4'))
    mesh.polygons.foreach_set('use_smooth',np.ones(len(slots),dtype=bool))
    mesh.update()
    mesh.normals_split_custom_set_from_vertices(n.tolist())
    mesh.update()
    m=mesh.attributes.new('Author normal','FLOAT_VECTOR','POINT')
    m.data.foreach_set('vector',n.ravel())
    for i in (0,1):
        layer=mesh.uv_layers.new(name='UV'+str(i),do_init=False)
        layer.uv.foreach_set('vector',np.concatenate(uv[i]).astype('<f4').ravel())
    paint=mesh.color_attributes.new(name='Color',type='FLOAT_COLOR',domain='CORNER')
    paint.data.foreach_set('color',np.concatenate(colors).astype('<f4').ravel())
    for name,delta in dn.items():
        if delta:
            layer=mesh.attributes.new('Normal delta '+name,'FLOAT_VECTOR','POINT')
            layer.data.foreach_set('vector',np.concatenate(delta).ravel())
    mesh['flex_geometry_hash']=digest(xyz,tri.astype('<i4'))
    mesh['flex_split_hash']=digest(field(mesh.corner_normals,'vector',3))
    obj.data=mesh
    if keys:
        obj.shape_key_add(name='Basis')
        for i,(name,delta) in enumerate(keys.items()):
            key=obj.shape_key_add(name=name,from_mix=False)
            key.data.foreach_set('co',(xyz+np.concatenate(delta)).ravel())
            key.value=target['weights'][i]
    bpy.data.meshes.remove(previous)
    mesh.name=original_name


def animations(doc,raw):
    for clip in doc.get('animations',[]):
        for channel in clip['channels']:
            s=clip['samplers'][channel['sampler']]
            target=channel['target']
            obj=doc['nodes'][target['node']]['name']
            loc=target['path']
            data=array(doc,raw,s['output'])
            if loc=='rotation':
                entries=np.c_[data[:,3],data[:,0],-data[:,2],data[:,1]]
            elif loc=='translation':
                entries=blender_vectors(data)
            else:
                raise ValueError('Unexpected animation transform '+loc)
            yield (clip['name'],obj,loc),array(doc,raw,s['input']).ravel(),entries,s['interpolation']


def native_curves(key):
    clip,obj,loc=key
    action=bpy.data.actions[clip+' / '+obj]
    name={'translation':'location','rotation':'rotation_quaternion'}[loc]
    return sorted((f for f in action.fcurves if f.data_path==name),key=lambda f:f.array_index)


def update_actions(before,after):
    initial={k:(t,v,interp) for k,t,v,interp in animations(*before)}
    scene=bpy.context.scene
    fps=scene.render.fps/scene.render.fps_base
    changes=[]
    for k,t,v,interp in animations(*after):
        old_t,old_v,old_interpolation=initial[k]
        if np.array_equal(old_t,t) and np.array_equal(old_v,v) and old_interpolation==interp:
            continue
        if interp!='LINEAR':
            raise ValueError('Expected linear authored motion '+str(k))
        for f in native_curves(k):
            keys=f.keyframe_points
            if len(keys)!=len(t):
                raise ValueError('Unexpected pilot key count change '+str(k))
            keys.foreach_set('co',np.column_stack((t*fps,v[:,f.array_index])).astype('<f4').ravel())
            for key in keys:
                key.interpolation='LINEAR'
            f.update()
        changes.append(k[:2])
    return changes


def assemble(source,target,destination):
    before=glb(source);after=glb(target)
    a,b=before;d,e=after
    if a['nodes']!=d['nodes']:
        raise ValueError('Expected intact R3/R4 node identities and local transforms')
    for name in ('materials','images','textures','samplers','extensions'):
        if a.get(name)!=d.get(name):
            raise ValueError('Unexpected changed appearance contract '+name)
    objects={n['name']:bpy.data.objects[n['name']] for n in d['nodes']}
    changed=[]
    for n in d['nodes']:
        if 'mesh' not in n:continue
        spec=d['meshes'][n['mesh']]
        previous=a['meshes'][n['mesh']]
        if [(p.get('material'),p.get('extensions')) for p in previous['primitives']] != [(p.get('material'),p.get('extensions')) for p in spec['primitives']]:
            raise ValueError('Unexpected material binding change on '+n['name'])
        if mesh_signature(a,b,previous)!=mesh_signature(d,e,spec):
            make_editable_mesh(objects[n['name']],spec,d,e)
            changed.append(n['name'])
    tracks=update_actions(before,after)
    scene=bpy.context.scene
    contract=json.loads(scene['flex_scene_contract'])
    contract['asset']=d['asset']
    s=d['scenes'][d.get('scene',0)]
    contract['scene']={k:v for k,v in s.items() if k!='nodes'}
    scene['flex_scene_contract']=json.dumps(contract,ensure_ascii=False)
    if len(bpy.data.libraries)!=1:
        raise ValueError('Expected a single linked materials library')
    lib=bpy.data.libraries[0]
    shelf=Path(bpy.path.abspath(lib.filepath))
    destination.parent.mkdir(parents=True,exist_ok=True)
    copy=destination.parent/shelf.name
    if copy.exists() and sha256(copy.read_bytes()).digest()!=sha256(shelf.read_bytes()).digest():
        raise ValueError('Incompatible adjacent material library')
    if not copy.exists():
        shutil.copyfile(shelf,copy)
    lib.filepath='//'+shelf.name
    bpy.context.view_layer.update()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(destination),compress=True,relative_remap=False)
    return {'meshObjectsReplaced':changed,'actionsUpdated':tracks,'objects':len(objects),'sharedLibrary':shelf.name}


def check_appearances(doc,raw):
    """Map Blender's full author palette onto compact GLB material/texture indices by content."""
    scene=json.loads(bpy.context.scene['flex_scene_contract'])
    palette=bpy.data.meshes['Flex material palette'].materials
    saved={}
    existing=set()
    for image in bpy.data.images:
        if image.packed_file is None:continue
        key=sha256(image.packed_file.data).hexdigest()
        existing.add(key)
        if image.library is None and 'flex_image_index' in image:
            saved[image['flex_image_index']]=key
    hashes=[]
    for im in doc.get('images',[]):
        view=doc['bufferViews'][im['bufferView']]
        start=view.get('byteOffset',0)
        key=sha256(raw[start:start+view['byteLength']]).hexdigest()
        if key not in existing:
            raise ValueError('Model image is missing from native sources: '+im['name'])
        hashes.append(key)
    def normalize(mat,textures,samplers,source):
        result=deepcopy(mat)
        result.pop('extras',None)
        blocks=[result,result.get('pbrMetallicRoughness',{}),*result.get('extensions',{}).values()]
        for block in blocks:
            for k,v in block.items():
                if not k.endswith('Texture') or not isinstance(v,dict):continue
                t=textures[v['index']]
                v['index']={'pixels':source[t['source']],'sampler':samplers[t['sampler']] if 'sampler' in t else None}
        return result
    verified=set()
    def check(native,expected):
        pair=(native.as_pointer(),expected)
        if pair in verified:return
        native_pbr=json.loads(native['flex_pbr'])
        actual=normalize(native_pbr,scene['textures'],scene['samplers'],saved)
        wanted=normalize(doc['materials'][expected],doc['textures'],doc['samplers'],hashes)
        if actual!=wanted:
            # Blender stores editable Principled floats with single precision.
            def rounded(v):
                if isinstance(v,dict):return {k:rounded(x) for k,x in v.items()}
                if isinstance(v,list):return [rounded(x) for x in v]
                return round(v,5) if isinstance(v,float) else v
            if rounded(actual)!=rounded(wanted):
                raise ValueError('Different original PBR binding '+native.name+': '+str((actual,wanted)))
        verified.add(pair)
    slots=variants=0
    for n in doc['nodes']:
        if 'mesh' not in n:continue
        mesh=bpy.data.objects[n['name']].data
        records=json.loads(mesh['flex_parts'])
        for j,p in enumerate(doc['meshes'][n['mesh']]['primitives']):
            check(mesh.materials[j],p['material'])
            slots+=1
            ext='KHR_materials_variants'
            native=records[j].get('extensions',{}).get(ext,{}).get('mappings',[])
            target=p.get('extensions',{}).get(ext,{}).get('mappings',[])
            if len(native)!=len(target):
                raise ValueError('Different variant count '+n['name'])
            for a,b in zip(native,target):
                if a['variants']!=b['variants']:raise ValueError('Different variant selection')
                check(palette[a['material']],b['material'])
                variants+=1
    return {'packedImages':len(hashes),'materialPaletteBindings':len(verified),
            'primitiveMaterialSlots':slots,'variantBindings':variants}


def verify(path):
    """Compare actual reopened Blender vertices, corner normals/UVs, morphs and NLA actions to the target GLB."""
    doc,raw=glb(path)
    scene=bpy.context.scene
    peak={}
    def compare(k,x,y,tol):
        if x.shape!=y.shape:
            raise ValueError(f'{obj.name}: shape {k}: {x.shape} != {y.shape}')
        err=float(np.max(np.abs(x.astype('f8')-y))) if len(x) else 0
        if err>tol:
            raise ValueError(f'{obj.name}: {k} max error {err} > {tol}')
        peak[k]=max(peak.get(k,0),err)
    count=0
    triangles=0
    shape_names=[]
    for node in doc['nodes']:
        obj=bpy.data.objects[node['name']]
        if 'mesh' not in node:continue
        count+=1
        mesh=obj.data
        spec=doc['meshes'][node['mesh']]
        mesh.calc_loop_triangles()
        corners=field(mesh.loop_triangles,'loops',3,'i4')
        slots=field(mesh.loop_triangles,'material_index',1,'i4').ravel()
        vi=field(mesh.loops,'vertex_index',1,'i4').ravel()
        rest=field(mesh.vertices,'co',3)
        base_norm=field(mesh.attributes['Author normal'].data,'vector',3)
        split=field(mesh.corner_normals,'vector',3)
        use_auth=(not mesh.get('Use Blender corner normals',False)
            and digest(rest,vi[corners].astype('i4'))==mesh.get('flex_geometry_hash')
            and digest(split)==mesh.get('flex_split_hash'))
        co=mesh.shape_keys.key_blocks if mesh.shape_keys else None
        if co:
            rest=field(co[0].data,'co',3)
            shape_names.append(obj.name)
        for ix,p in enumerate(spec['primitives']):
            index=array(doc,raw,p['indices']).ravel()
            loc=corners[slots==ix].ravel()
            ids=vi[loc]
            a=p['attributes']
            triangles+=len(index)//3
            compare('POSITION',gltf_vectors(rest[ids]),array(doc,raw,a['POSITION'])[index],1e-7)
            n=base_norm[ids] if use_auth else split[loc]
            compare('NORMAL',gltf_vectors(n),array(doc,raw,a['NORMAL'])[index],1.5e-4)
            for j in (0,1):
                ch='TEXCOORD_'+str(j)
                if ch in a:
                    u=field(mesh.uv_layers['UV'+str(j)].uv,'vector',2)[loc]
                    u[:,1]=1-u[:,1]
                    compare(ch,u,array(doc,raw,a[ch])[index],3e-5)
            if 'COLOR_0' in a:
                rgb=field(mesh.color_attributes['Color'].data,'color',4)[loc,:3]
                compare('COLOR_0',rgb,array(doc,raw,a['COLOR_0'])[index,:3],2e-6)
            for j,t in enumerate(p.get('targets',[])):
                name=spec['extras']['targetNames'][j]
                delta=field(co[name].data,'co',3)-rest
                compare('morph POSITION',gltf_vectors(delta[ids]),array(doc,raw,t['POSITION'])[index],2e-8)
                if 'NORMAL' in t:
                    dn=field(mesh.attributes['Normal delta '+name].data,'vector',3)
                    compare('morph NORMAL',gltf_vectors(dn[ids]),array(doc,raw,t['NORMAL'])[index],2e-6)
                if abs(co[name].value-node.get('weights',spec['weights'])[j])>1e-6:
                    raise ValueError('Different installed pose '+obj.name)
    checks=0
    for k,t,entries,interp in animations(doc,raw):
        for curve in native_curves(k):
            key=field(curve.keyframe_points,'co',2)
            compare('action time (s)',key[:,0,None]/(scene.render.fps/scene.render.fps_base),t[:,None],1e-6)
            compare('action values',key[:,1,None],entries[:,curve.array_index,None],1e-6)
            if any(i.interpolation!=interp for i in curve.keyframe_points):
                raise ValueError('Different action interpolation')
        checks+=1
    parent={doc['nodes'][c]['name']:n['name'] for n in doc['nodes'] for c in n.get('children',[])}
    for n in doc['nodes']:
        o=bpy.data.objects[n['name']]
        if (o.parent.name if o.parent else None)!=parent.get(o.name):
            raise ValueError('Different object parent '+o.name)
    if json.loads(scene['flex_scene_contract'])['asset']!=doc['asset']:
        raise ValueError('Different model revision in scene contract')
    # The native objects are transformed in Blender Z-up, the reference in glTF Y-up.
    from mathutils import Matrix,Quaternion,Vector
    remap=Matrix(((1,0,0,0),(0,0,-1,0),(0,1,0,0),(0,0,0,1)))
    for n in doc['nodes']:
        obj=bpy.data.objects[n['name']]
        if 'matrix' in n:
            g=Matrix(np.asarray(n['matrix']).reshape(4,4).T)
        else:
            x,y,z,w=n.get('rotation',[0,0,0,1])
            g=Matrix.LocRotScale(Vector(n.get('translation',[0,0,0])),Quaternion((w,x,y,z)),Vector(n.get('scale',[1,1,1])))
        compare('object local transform',np.asarray(obj.matrix_local),np.asarray(remap@g@remap.inverted()),3e-6)
    appearances=check_appearances(doc,raw)
    links=[(l.name,l.filepath) for l in bpy.data.libraries]
    if links!=[('Flex_Temperature_Materials.blend','//Flex_Temperature_Materials.blend')]:
        raise ValueError('Missing local shared material library')
    return {'nodes':len(doc['nodes']),'meshObjects':count,'triangles':triangles,'nativeActionChannels':checks,
            'morphObjects':sorted(shape_names),'linkedLibrary':dict(links),'appearance':appearances,'maxErrorByField':peak}


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    sub=cli.add_subparsers(dest='mode',required=True)
    make=sub.add_parser('restore')
    make.add_argument('--baseline-lod0',type=Path,required=True)
    make.add_argument('--target',type=Path,required=True)
    make.add_argument('--out',type=Path,required=True)
    check=sub.add_parser('verify')
    check.add_argument('--target',type=Path,required=True)
    for p in (make,check):
        p.add_argument('--report',type=Path)
    args=cli.parse_args(sys.argv[sys.argv.index('--')+1:])
    result=(assemble(args.baseline_lod0,args.target,args.out.resolve())
            if args.mode=='restore' else verify(args.target))
    report=json.dumps(result,indent=2,ensure_ascii=False)
    if args.report:args.report.write_text(report+'\n')
    print(report,flush=True)
