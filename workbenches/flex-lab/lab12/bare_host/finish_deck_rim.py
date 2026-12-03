"""Fit one continuous, 1 mm thick return into the existing black deck surround."""
from pathlib import Path
import json
import sys
import bmesh
import bpy
import numpy as np

LAB=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(LAB/'deck_fit'))
from tile_planar import plane

def finish(outline):
    mesh=bpy.data.objects['FLEX_BODY_MESH'].data
    if mesh.get('deckOutline08'):
        return
    bm=bmesh.new()
    bm.from_mesh(mesh)
    slot=mesh.materials.find('MAT_FLEX_PAINT_BLACK')
    uv=bm.loops.layers.uv['UVMap.003']
    def xz(v):
        return np.array([v.co.x,-v.co.y])*1000
    def height(v):
        return v.co.z*1000
    # Remove the previous A1-only return. It is a separate patch in this master.
    old=[v for v in bm.verts if min(abs(xz(v)[0]+103.25),abs(xz(v)[0]-144.75))<.006
         and -497.01<=xz(v)[1]<=-422.70 and -6.01<=height(v)<=-4.99]
    assert len(old) in (0,8)
    patch={f for v in old for f in v.link_faces}
    assert len(patch) in (0,11) and all(f.material_index==slot for f in patch)
    bmesh.ops.delete(bm,geom=list(patch),context='FACES')
    # The legacy front rim had only 0.5 mm clearance. Move its buried cut edge back
    # before joining the return, so it cannot intrude through the revised aperture.
    for v in bm.verts:
        x,z=xz(v)
        if abs(z-10.5)<.005 and -8.01<=height(v)<=-4.99 and min(abs(x-k) for k in (-113.5,231.21,571.21))<.01:
            v.co.y=-.0115
    rough=[(-113.5,11.5),(231.21,11.5),(571.21,11.5),(571.21,-422.71),
           (231.21,-422.71),(150.21,-422.71),(150.21,-503.21),(-108.79,-503.21),(-113.5,-422.71)]
    black_top={v for f in bm.faces if f.material_index==slot for v in f.verts if abs(height(v)+5)<.001}
    outer=[]
    for approx in rough:
        v=min(black_top,key=lambda v:np.linalg.norm(xz(v)-approx))
        assert np.linalg.norm(xz(v)-approx)<.02
        outer.append(xz(v).round(4))
    ring=np.asarray(outline)
    planar=plane([outer],[ring])
    # The new return ends above the independent silver support.
    top,bottom=-5.,-6.
    lookup={}
    def vertex(point,h):
        x,z=np.round(point,4)
        key=x,z,h
        if key not in lookup:
            lookup[key]=bm.verts.new((x/1000,-z/1000,h/1000))
        return lookup[key]
    tile=next(t['appearance']['grainTileMm'] for t in json.loads(
        (LAB.parents[2]/'assets/material-archetypes/flex-surface-catalog.json').read_text())['tokens'] if t['id']=='flex.paint.black')
    protected=bm.faces.layers.int.new("deck_perimeter")
    def face(vertices):
        f=bm.faces.new(vertices)
        f[protected]=1
        f.material_index=slot;f.normal_update()
        axis=max(range(3),key=lambda a:abs(f.normal[a]))
        for lp in f.loops:
            co=lp.vert.co
            lp[uv].uv=(co[(axis+1)%3]*1000/tile,co[(axis+2)%3]*1000/tile)
            for layers,elem in ((bm.loops.layers,lp),(bm.verts.layers,lp.vert)):
                for layer in [*layers.color.values(),*layers.float_color.values()]:
                    elem[layer]=(1,1,1,1)
        return f
    for tri in planar:
        a,b,c=tri
        if (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])>0:
            tri=tri[::-1]
        face([vertex(pt,top) for pt in tri])
        face([vertex(pt,bottom) for pt in tri[::-1]])
    if np.sum(ring[:,0]*np.roll(ring[:,1],-1)-ring[:,1]*np.roll(ring[:,0],-1))<0:
        ring=ring[::-1]
    for a,b in zip(ring,np.roll(ring,-1,axis=0)):
        face([vertex(a,top),vertex(a,bottom),vertex(b,bottom),vertex(b,top)])
    bm.to_mesh(mesh);bm.free();mesh.update()
    mesh['deckOutline08']=True
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath,compress=True)

if __name__=='__main__':
    finish(json.loads(Path(sys.argv[-1]).read_text()))
