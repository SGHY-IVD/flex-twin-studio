"""Blender BVH hemispherical AO of real tip/well shell primitives. Input distances in metres."""
from pathlib import Path
import json
import sys
import math
import struct

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from cavity import target, geometry

SAMPLES=192
HALF_LIFE=.011
MAX_DISTANCE=.03
directions=[]
for i in range(SAMPLES):
    r=math.sqrt((i+.5)/SAMPLES)
    a=math.tau*i*((math.sqrt(5)-1)/2)
    directions.append((r*math.cos(a),r*math.sin(a),math.sqrt(1-r*r)))


def visibility(pos,norm,tree):
    n=Vector(norm).normalized()
    a=Vector((0,1,0)) if abs(n.y)<.9 else Vector((0,0,1))
    tangent=n.cross(a).normalized()
    bitangent=n.cross(tangent)
    p=Vector(pos)+n*.000012
    blocked=0.
    for x,y,z in directions:
        d=tangent*x+bitangent*y+n*z
        hit=tree.ray_cast(p,d,MAX_DISTANCE)[3]
        if hit is not None:
            blocked+=math.exp(-math.log(2)*(hit/HALF_LIFE)**2)
    return 1-blocked/SAMPLES


def bake(pos,norm,faces,kind):
    # Equivalent points on the rotational profile (tip) or periodic lattice (well)
    # share their representative sample. Cast against the complete real shell mesh.
    if kind=="tip":
        radial=np.linalg.norm(pos[:,[0,2]],axis=1)
        dot=np.sum(pos[:,[0,2]]*norm[:,[0,2]],axis=1)/np.maximum(radial,1e-9)
        keys=np.stack((np.rint(pos[:,1]*1e6),np.rint(radial*1e6),np.rint(dot*120),np.rint(norm[:,1]*120)),axis=1)
    else:
        pitch=.0045 if np.ptp(pos[:,0])>.1 and len(pos)==21504 else .009
        periodic=np.mod(pos[:,[0,2]]+pitch*.201,pitch)
        keys=np.concatenate((np.rint(periodic*1e6),np.rint(pos[:,1,None]*1e6),np.rint(norm*100)),axis=1)
    _,first,index=np.unique(keys.astype("i4"),axis=0,return_index=True,return_inverse=True)
    tree=BVHTree.FromPolygons(pos.tolist(),faces.tolist(),all_triangles=True)
    val=np.array([round(255*visibility(pos[i],norm[i],tree)) for i in first],dtype="u1")
    return val[index].ravel(),len(first)


result={}; reports=[]
for path in sorted((HERE.parent/"base/models").rglob("*.glb")):
    raw=path.read_bytes();sz=struct.unpack_from("<I",raw,12)[0];d=json.loads(raw[20:20+sz]);b=raw[28+sz:]
    for m in d["meshes"]:
        for pr in m["primitives"]:
            kind=target(m,d["materials"][pr["material"]])
            if not kind:
                continue
            dg,pos,norm,faces=geometry(d,b,pr)
            if dg in result:
                continue
            v,groups=bake(pos,norm,faces,kind)
            result[dg]=v
            row={"geometry":dg,"mesh":m["name"],"source":path.name,"vertices":len(v),"representative_points":groups,"visibility_p5_p50_p95":np.round(np.percentile(v,[5,50,95])/255,3).tolist()}
            print("BAKE",row,flush=True);reports.append(row)
np.savez_compressed(HERE/"cavity_visibility.npz",**result)
(HERE/"cavity_bake.json").write_text(json.dumps({"blender":bpy.app.version_string,"samples":SAMPLES,"ray_distance_mm":MAX_DISTANCE*1000,"obstruction_half_weight_mm":HALF_LIFE*1000,"meshes":reports},indent=2)+"\n")
