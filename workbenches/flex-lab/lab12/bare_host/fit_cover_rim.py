"""Extend the three existing rear rim edges toward the measured cover, in body-local millimetres."""
from pathlib import Path
import json
import sys
import bpy
import bmesh

LAB=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(LAB/'caddies'))
from deck_mount import WIDE_LENGTH
spec=json.loads((LAB/'frame_alignment/measured-profiles.json').read_text())
obj=bpy.data.objects['FLEX_BODY_MESH']
mesh=obj.data
if not (mesh.get('a1Plate247Rim') or mesh.get('deckOutline08')):
    center_x=sum(x for x,z in spec['capScrewCentresXZ'])/2
    center_z=sum(z for x,z in spec['capScrewCentresXZ'])/2
    clearance=.5  # Legacy A1-only patch, superseded by finish_deck_rim.py.
    left=center_x-WIDE_LENGTH/2-clearance
    right=center_x+WIDE_LENGTH/2+clearance
    rear=center_z-spec['expansionCover']['widthMm']/2-clearance
    bm=bmesh.new()
    bm.from_mesh(mesh)
    slot=mesh.materials.find('MAT_FLEX_PAINT_BLACK')
    assert slot>=0
    uv=bm.loops.layers.uv.get('UVMap.003')
    assert uv is not None
    tile_mm=next(t['appearance']['grainTileMm'] for t in json.loads(
        (LAB.parents[2]/'assets/material-archetypes/flex-surface-catalog.json').read_text())['tokens']
        if t['id']=='flex.paint.black')
    def rim_near(x,z):
        candidates=[v for v in bm.verts if abs(v.co.z+.005)<.00001]
        v=min(candidates,key=lambda v:(v.co.x*1000-x)**2+(-v.co.y*1000-z)**2)
        assert abs(v.co.x*1000-x)<.03 and abs(-v.co.y*1000-z)<.03
        return v.co.x*1000,-v.co.y*1000
    outer=[rim_near(x,z) for x,z in [(-113.5,-422.71),(-108.79,-503.21),(150.21,-503.21),(150.21,-422.71)]]
    inner=[(left,outer[0][1]),(left,rear),(right,rear),(right,outer[-1][1])]
    grid={}
    def vertex(pt,height):
        k=(*pt,height)
        if k not in grid:grid[k]=bm.verts.new((pt[0]/1000,-pt[1]/1000,height/1000))
        return grid[k]
    def face(points):
        f=bm.faces.new([vertex(pt,h) for pt,h in points])
        f.material_index=slot
        f.normal_update()
        axis=max(range(3),key=lambda i:abs(f.normal[i]))
        for lp in f.loops:
            co=lp.vert.co
            lp[uv].uv=(co[(axis+1)%3]*1000/tile_mm,co[(axis+2)%3]*1000/tile_mm)
            for layer in bm.loops.layers.color.values():lp[layer]=(1,1,1,1)
            for layer in bm.loops.layers.float_color.values():lp[layer]=(1,1,1,1)
            for layer in bm.verts.layers.float_color.values():lp.vert[layer]=(1,1,1,1)
            for layer in bm.verts.layers.color.values():lp.vert[layer]=(1,1,1,1)
    top,bottom=-5.,-6.
    for i in range(3):
        a,b,c,d=outer[i],outer[i+1],inner[i+1],inner[i]
        face([(a,top),(d,top),(c,top),(b,top)])
        face([(a,bottom),(b,bottom),(c,bottom),(d,bottom)])
        face([(d,top),(d,bottom),(c,bottom),(c,top)])
    for a,b in [(outer[0],inner[0]),(inner[-1],outer[-1])]:
        face([(a,top),(a,bottom),(b,bottom),(b,top)])
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    mesh['a1Plate247Rim']=True
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath,compress=True)
