"""Cosine-weighted, finite-distance visibility of the actual installed lower Flex shell above the bench."""
import bpy,math,json,struct,zlib
from pathlib import Path
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE=Path(__file__).resolve().parent
DIST=.16
W,H=240,206
N=96
root=bpy.data.objects['FLEX_LAB_DEVICE']
body=bpy.data.objects['FLEX_BODY_MESH']
table=bpy.data.objects['RESIN_SLAB']
bpy.context.view_layer.update()
inverse=root.matrix_world.inverted()
co=[inverse@body.matrix_world@v.co for v in body.data.vertices]
floor=max((inverse@table.matrix_world@Vector(p)).z for p in table.bound_box)
body.data.calc_loop_triangles()
triangles=[tuple(t.vertices) for t in body.data.loop_triangles if min(co[i].z for i in t.vertices)<floor+DIST+.002 and max(co[i].z for i in t.vertices)>floor-.003]
tree=BVHTree.FromPolygons(co,triangles,all_triangles=True)
ids={i for poly in triangles for i in poly}
x0=min(co[i].x for i in ids)-DIST-.012;x1=max(co[i].x for i in ids)+DIST+.012
z0=min(-co[i].y for i in ids)-DIST-.012;z1=max(-co[i].y for i in ids)+DIST+.012
# The surface map uses local x and Three z as positive U and V.
directions=[]
for phase in range(17):
    batch=[]
    for k in range(N):
        r=math.sqrt((k+.5)/N);a=2*math.pi*(k*.6180339887498949+phase/17.)
        batch.append(Vector((r*math.cos(a),r*math.sin(a),math.sqrt(1-r*r))))
    directions.append(batch)
visibility=np.ones((H,W),np.float32)
src_z=floor-.00012
for j in range(H):
    y=-(z0+(j+.5)*(z1-z0)/H)
    for i in range(W):
        pos=Vector((x0+(i+.5)*(x1-x0)/W,y,src_z));occ=0
        for d in directions[((i*547+j*499)^((i*j)*3))%17]:
            _,_,_,dist=tree.ray_cast(pos,d,DIST)
            if dist is not None:
                t=max(0,min(1,dist/DIST));occ+=1-t*t*(3-2*t)
        visibility[j,i]=1-occ/N
# One sub-centimetre reconstruction filter removes trace quantisation along the support perimeter.
p=np.pad(visibility,1,mode='edge')
visibility=(4*visibility+2*(p[1:-1,:-2]+p[1:-1,2:]+p[:-2,1:-1]+p[2:,1:-1])+(p[:-2,:-2]+p[2:,2:]+p[:-2,2:]+p[2:,:-2]))/16
data=np.rint(np.clip(visibility,0,1)*255).astype('uint8')[::-1]
def chunk(k,v):return struct.pack('>I',len(v))+k+v+struct.pack('>I',zlib.crc32(k+v))
png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',W,H,8,0,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(b'\x00'+row.tobytes() for row in data),9))+chunk(b'IEND',b'')
out=HERE/'baked';(out/'contact.png').write_bytes(png)
manifest={'root':root.name,'occluder':body.name,'receiver':table.name,'xzBounds':[x0,z0,x1,z1],'baseY':floor,'radius':DIST,'samplesPerTexel':N,'size':[W,H],'triangles':len(triangles),'encoding':'linear grayscale visibility, white = unoccluded'}
(out/'contact.json').write_text(json.dumps(manifest,indent=2))
print('R08 CONTACT',manifest,np.quantile(visibility,[0,.05,.5,.9,1]))
