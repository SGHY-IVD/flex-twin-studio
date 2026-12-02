"""Apply localized, precomputed cuts in triangle coordinates to one R07 GLB.

The map is authored in millimetres but all geometry stays in its original local
coordinates. UV sets, vertex colours, tangents and normals follow the same
barycentric interpolation as the vertex positions. Existing nodes, pivots and
animation targets retain their IDs. The original mesh of a detached engineering
helper is recoverable through fdt_overlay_mesh.
"""
from pathlib import Path
from functools import lru_cache
from copy import deepcopy
import json
import numpy as np
try:
    from .data import array
except ImportError:
    from data import array

@lru_cache(maxsize=1)
def _plan():
    return json.loads(Path(__file__).with_name('fix_plan.json').read_text())

def _append(d, out, values, model, target):
    arr = np.ascontiguousarray(values)
    out.extend(bytes(-len(out) % 4))
    view = {'buffer':0,'byteOffset':len(out),'byteLength':arr.nbytes,'target':target}
    d['bufferViews'].append(view)
    out.extend(arr.tobytes())
    access = {key:model[key] for key in ('type','componentType','normalized') if key in model}
    access.update(bufferView=len(d['bufferViews'])-1, count=len(arr))
    if 'min' in model:
        access.update(min=arr.min(axis=0).reshape(-1).tolist(), max=arr.max(axis=0).reshape(-1).tolist())
    d['accessors'].append(access)
    return len(d['accessors'])-1

def _cut(d,b,out,prim,edits):
    att=prim['attributes']
    ids=(array(d,b,prim['indices']).reshape(-1,3) if 'indices' in prim else
         np.arange(d['accessors'][att['POSITION']]['count']).reshape(-1,3))
    mask=np.ones(len(ids),bool)
    new,weights=[],[]
    for index,coords in edits.items():
        i=int(index)
        mask[i]=False
        for tri in coords:
            new.extend([ids[i]]*3)
            weights.extend(tri)
    old_count=d['accessors'][att['POSITION']]['count']
    ix=ids[mask].ravel()
    if new:
        new=np.asarray(new)
        w=np.asarray(weights).reshape(-1,3,1)
        for key,accessor in list(att.items()):
            orig=array(d,b,accessor)
            extra=(orig[new]*w).sum(axis=1)
            if key in ('NORMAL','TANGENT'):
                mag=np.linalg.norm(extra[:,:3], axis=1, keepdims=True)
                extra[:,:3]/=np.maximum(mag,1e-20)
                if key=='TANGENT':
                    extra[:,3]=np.where(extra[:,3]>=0,1,-1)
            if orig.dtype.kind in 'iu':
                extra=np.rint(extra)
            rows=np.concatenate((orig,extra.astype(orig.dtype)))
            att[key]=_append(d,out,rows,d['accessors'][accessor],34962)
        ix=np.concatenate((ix,np.arange(old_count,old_count+len(new))))
    if not len(ix):
        return False
    indexed32=ix.max()>65535
    values=ix.astype('<u4' if indexed32 else '<u2').reshape(-1,1)
    prim['indices']=_append(d,out,values,{'componentType':5125 if indexed32 else 5123,'type':'SCALAR'},34963)
    return True

def apply_profile(doc,binary,asset_id):
    key=str(asset_id).removesuffix('.glb')
    item=_plan().get(key)
    if not item:
        return doc,binary
    nodes={n.get('name'):n for n in doc['nodes']}
    for name in item['overlays']:
        n=nodes[name]
        if 'mesh' in n:
            n.setdefault('extras',{}).update(fdt_overlay_mesh=n.pop('mesh'),fdt_render_layer='engineering',fdt_visible_default=False)
    if not item['cuts']:
        return doc,binary
    if doc.get('asset',{}).get('extras',{}).get('flexR08SurfaceRepair'):
        return doc,binary
    out=bytearray(binary[:doc['buffers'][0]['byteLength']])
    for name,changes in item['cuts'].items():
        n=nodes[name]
        mesh=deepcopy(doc['meshes'][n['mesh']])
        surviving=[]
        for pi,prim in enumerate(mesh['primitives']):
            edits=changes.get(str(pi))
            if not edits or _cut(doc,binary,out,prim,edits):
                surviving.append(prim)
        if surviving:
            mesh['primitives']=surviving
            doc['meshes'].append(mesh)
            n['mesh']=len(doc['meshes'])-1
        else:
            n.setdefault('extras',{})['fdt_coincident_original_mesh']=n.pop('mesh')
    doc['buffers'][0]['byteLength']=len(out)
    doc['asset'].setdefault('extras',{})['flexR08SurfaceRepair']=True
    return doc, bytes(out)

patch=apply_profile
