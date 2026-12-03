"""Transfer registered receiver holes from the supplied STEP into the fitted host frame."""
from pathlib import Path
import sys
import json
import numpy as np
import cadquery as cq
from OCP.BRepAdaptor import BRepAdaptor_Surface

LAB=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(LAB))
sys.path.insert(0,str(LAB/'lab12'/'heater_shaker_master'/'Sources'))
from lab12.refine125.chassis.measure import CAD_TO_BODY_MM, occurrences
from lab12.frame_alignment.bake import extrusion
from lab11.wide.geometry import accessor
from shaker_glb import read,write,locate,values,compact_binary


def solid_mesh(shape,shift):
    pos,tri=shape.tessellate(.08,.32)
    return np.asarray([p.toTuple() for p in pos])[np.asarray(tri)] + shift


def fit(src,step,out,report):
    profile=json.loads((LAB/'lab12/frame_alignment/measured-profiles.json').read_text())
    pattern=profile['parts']['415-00388']
    sheet=extrusion(pattern['outlines'],pattern['axes'],pattern['slab'],pattern['thickness'])
    origin=np.array(pattern['occurrences'][0])[:,3]
    sheet=sheet.translate(tuple(origin))
    mask=extrusion([profile['clipTopSheetToExistingRimXZ']],[0,2],-11,7)
    sheet=sheet.intersect(mask)
    def post_reliefs(part,shape):
        bounds=shape.BoundingBox()
        cutters=[cq.Solid.makeCylinder(g['radius'],10,cq.Vector(x,-16,z),cq.Vector(0,1,0))
                 for g in profile['caddyPostClearance'] if part in g['parts'] for x,z in g['centresXZ']
                 if all((x-hx)**2+(z-hz)**2>(g['radius']+2.375)**2 for hx,hz in axes)
                 if bounds.xmin-g['radius']<x<bounds.xmax+g['radius'] and bounds.zmin-g['radius']<z<bounds.zmax+g['radius']]
        return shape.cut(*cutters) if cutters else shape
    axes=set();block_shapes=[]
    for name,shape,pose in occurrences(step):
        if name.startswith('415-00388 '):
            for face in shape.moved(pose).Faces():
                if face.geomType()!='CYLINDER':continue
                cyl=BRepAdaptor_Surface(face.wrapped).Cylinder()
                if abs(cyl.Radius()-2.375)>.001 or abs(cyl.Axis().Direction().Y())<.999:continue
                center=np.array(cyl.Location().Coord())+CAD_TO_BODY_MM
                axes.add(tuple(center[[0,2]].round(3)))
        if name.startswith('415-00395 '):
            placed=shape.moved(pose).translate(tuple(CAD_TO_BODY_MM))
            block_shapes.append(placed)
    sheet=post_reliefs('415-00388',sheet)
    blocks=[solid_mesh(post_reliefs('415-00395',shape),0) for shape in block_shapes]
    if len(axes)!=26 or len(blocks)!=26:raise ValueError((len(axes),len(blocks)))
    drills=[cq.Solid.makeCylinder(2.375,5,cq.Vector(x,-10,z),cq.Vector(0,1,0)) for x,z in sorted(axes)]
    sheet=sheet.cut(*drills)
    doc,buf=read(src);buf=bytearray(buf)
    m=doc['meshes'][doc['nodes'][locate(doc,'R124_DECK_UNDERFRAME')]['mesh']]
    rail,block,short=m['primitives']
    a=rail['attributes'];ix=values(doc,buf,rail['indices']).reshape(-1,3)
    xyz=values(doc,buf,a['POSITION'])[ix]*1000
    normal=values(doc,buf,a['NORMAL'])[ix]
    is_sheet=(xyz[:,:,1].min(1)>-9.201)&((xyz[:,:,1].max(1)>-9.199)|(normal[:,:,1].mean(1)<-.99))
    rail['indices']=accessor(doc,buf,ix[~is_sheet].ravel(),True)
    def make(tris,template):
        cross=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0])
        mag=np.linalg.norm(cross,axis=1);ok=mag>1e-8
        normals=cross[ok]/mag[ok,None];verts=tris[ok]/1000
        # Smooth circular sidewalls without smoothing the intersections with sheet faces.
        xyz_mm=tris[ok].reshape(-1,3)
        shading=np.repeat(normals,3,axis=0)
        wall=abs(shading[:,1])<.001
        for cx,cz in axes:
            direction=xyz_mm[:,[0,2]]-[cx,cz]
            radius=np.linalg.norm(direction,axis=1)
            on_bore=wall & ((abs(radius-2.375)<.003)|(abs(radius-1.65)<.003))
            into_bore=(direction*shading[:,[0,2]]).sum(1)<-.95*radius
            ids=np.flatnonzero(on_bore & into_bore)
            shading[ids,0]=-direction[ids,0]/radius[ids]
            shading[ids,2]=-direction[ids,1]/radius[ids]
        packed=np.column_stack((verts.reshape(-1,3),shading)).round(7)
        v,ind=np.unique(packed.astype('f4'),axis=0,return_inverse=True)
        attrs={'POSITION':accessor(doc,buf,v[:,:3]),'NORMAL':accessor(doc,buf,v[:,3:])}
        ax=np.argmax(abs(v[:,3:]),axis=1)
        uv=np.stack([v[np.arange(len(v)),(ax+1)%3],v[np.arange(len(v)),(ax+2)%3]],axis=1)/.016
        u=accessor(doc,buf,uv)
        for k in template['attributes']:
            if k.startswith('TEXCOORD_'):attrs[k]=u
        return {**template,'attributes':attrs,'indices':accessor(doc,buf,ind,True)}
    m['primitives']=[rail,make(np.concatenate(blocks),block),short,make(solid_mesh(sheet,0),rail)]
    write(out,*compact_binary(doc,buf))
    report.write_text(json.dumps({'cadPart':'415-00388','holeDiameterMm':4.75,'blockPart':'415-00395',
          'blockCenterBoreMm':3.3,'axesInBodyLocalXZMm':sorted(axes),'removedOldSheetTriangles':int(is_sheet.sum())},indent=2)+'\n')

if __name__=='__main__':
    fit(*map(Path,sys.argv[1:]))
