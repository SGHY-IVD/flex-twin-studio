"""Check Flex window sweeps against the actual fixed CAD and mounted HEPA assembly."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from scipy.spatial.transform import Rotation
from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
from vtkmodules.vtkCommonCore import vtkPoints
from vtkmodules.vtkCommonDataModel import vtkPolyData, vtkCellArray
from vtkmodules.vtkCommonTransforms import vtkTransform
from vtkmodules.vtkFiltersModeling import vtkCollisionDetectionFilter

LAB = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(LAB))
from lab09.build import legacy_pack
from lab10.enclosure.geometry import read
from lab10.modules.clips import read_track
from lab12.door.surface import AXES, UPPER, LOWER, OPEN, PANES, PULL

SAMPLES = 201


def placement(n):
    if 'matrix' in n:
        return np.array(n['matrix']).reshape(4,4).T
    m = translate(n.get('translation',[0,0,0]))
    m[:3,:3] = Rotation.from_quat(n.get('rotation',[0,0,0,1])).as_matrix() @ np.diag(n.get('scale',[1,1,1]))
    return m


def translate(xyz):
    m = np.eye(4)
    m[:3,3] = xyz
    return m


def rotate_x(angle):
    m = np.eye(4)
    m[:3,:3] = Rotation.from_euler('x',angle).as_matrix()
    return m


def submeshes(doc,binary,roots,skip=()):
    def visit(index,parent):
        n=doc['nodes'][index]
        m=parent @ placement(n)
        if 'mesh' in n:
            for p in doc['meshes'][n['mesh']]['primitives']:
                vertices = read(doc,binary,p['attributes']['POSITION']) @ m[:3,:3].T + m[:3,3]
                indices = read(doc,binary,p['indices']) if 'indices' in p else np.arange(len(vertices))
                yield n['name'], doc['materials'][p['material']]['name'], vertices[indices.reshape(-1,3)]
        for child in n.get('children',[]):
            if child not in skip:
                yield from visit(child,m)
    return [piece for i in roots for piece in visit(i,np.eye(4))]


def polydata(triangles):
    flat=np.ascontiguousarray(triangles.reshape(-1,3))
    coordinates=vtkPoints()
    coordinates.SetData(numpy_to_vtk(flat,deep=True))
    ids=np.arange(len(flat)).reshape(-1,3)
    cells=vtkCellArray()
    cells.SetCells(len(ids),numpy_to_vtkIdTypeArray(np.column_stack((np.full(len(ids),3),ids)).ravel(),deep=True))
    poly=vtkPolyData();poly.SetPoints(coordinates);poly.SetPolys(cells)
    return poly


def collision(a,b):
    test=vtkCollisionDetectionFilter()
    for i,mesh in enumerate((a,b)):
        test.SetInputData(i,polydata(mesh))
        test.SetTransform(i,vtkTransform())
    test.SetCollisionModeToFirstContact()
    test.SetNumberOfCellsPerNode(8)
    return test


def min_height_behind(tri,front):
    z=tri[:,:,2]
    behind=z<=front
    if not behind.any(): return np.inf
    minimum=tri[:,:,1][behind].min()
    for i,j in [(0,1),(1,2),(2,0)]:
        a=tri[behind[:,i]!=behind[:,j],i]
        b=tri[behind[:,i]!=behind[:,j],j]
        if len(a):
            y=a[:,1]+(b[:,1]-a[:,1])*(front-a[:,2])/(b[:,2]-a[:,2])
            minimum=min(minimum,float(y.min()))
    return minimum


def verify(models):
    pack=legacy_pack()
    body_file=models/'R03/robot/flex_robot_base_deck_rim_r02.glb'
    hepa_file=models/'R03/hepa/flex_hepa_uv_module.glb'
    d,b=pack.read_glb(body_file)
    h,hb=pack.read_glb(hepa_file)
    n={node['name']:i for i,node in enumerate(d['nodes'])}
    up,lo=n[UPPER],n[LOWER]
    up_rows=submeshes(d,b,[up],skip=(lo,))
    lo_rows=submeshes(d,b,[lo])
    moving={'upper':np.concatenate([tri for _,_,tri in up_rows])-AXES[0],
            'lower':np.concatenate([tri for _,_,tri in lo_rows])-(AXES[1]-AXES[0])}
    scene=h['scenes'][h.get('scene',0)]
    cfg=json.loads((LAB/'lab08/assembly/mounts.json').read_bytes())
    # Convert the workbench's X/right, Y/back, Z/up mounting datum to glTF xyz.
    xyz=next(v['R03/hepa/flex_hepa_uv_module']['absolute'] for v in cfg.values()
             if isinstance(v,dict) and isinstance(v.get('R03/hepa/flex_hepa_uv_module'),dict))
    hepa=np.concatenate([t for _,_,t in submeshes(h,hb,scene['nodes'])])+np.array([xyz[0],xyz[2],-xyz[1]])/1000
    frame,screen=[],[]
    for _,mat,t in submeshes(d,b,[n['FLEX_BODY_MESH']]):
        if mat in ('MAT_FLEX_SCREEN_R06','UI','MAT_FLEX_ANODIZED_R06'):
            slot=(t[:,:,1].min(axis=1)>.268)&(t[:,:,1].max(axis=1)<.422)&(t[:,:,2].min(axis=1)>.055)
            screen.extend(t[slot])
        mask=(t[:,:,2].max(axis=1)>.045)&(t[:,:,1].max(axis=1)>-.080)
        # The two fixed roof hinge blocks and captured pins physically mate with the moving leaves.
        for left in (-.150,.570):
            block=(t[:,:,0].min(axis=1)>left-.005)&(t[:,:,0].max(axis=1)<left+.045)
            block&=(t[:,:,1].min(axis=1)>.598)&(t[:,:,1].max(axis=1)<.639)&(t[:,:,2].min(axis=1)>.08)
            mask&=~block
        frame.extend(t[mask])
    fixed={'mountedHEPA':hepa,'touchscreen':np.asarray(screen),'frontFrame':np.asarray(frame)}
    tests={(name,leaf):collision(st,m) for name,st in fixed.items() for leaf,m in moving.items()}
    top_pane=np.concatenate([t for name,_,t in up_rows if name==PANES[0]])-AXES[0]
    opposite=np.concatenate([t for name,_,t in lo_rows if name in (PANES[1],PULL)])-(AXES[1]-AXES[0])
    tests['upperPane','lowerPaneAndPull']=collision(top_pane,opposite)
    clip=next(a for a in d['animations'] if a['name']==OPEN)
    tracks={}
    for ch in clip['channels']:
        s=clip['samplers'][ch['sampler']]
        ts=np.ravel(read_track(d,b,s['input']))
        q=np.array(read_track(d,b,s['output']))
        tracks[ch['target']['node']]=(ts,2*np.arctan2(q[:,0],q[:,3]))
    max_rates=[max(abs(np.diff(tracks[k][1])/np.diff(tracks[k][0]))) for k in (up,lo)]
    r_lower=np.linalg.norm(moving['lower'][:,:,1:],axis=2).max()
    r_upper=max(np.linalg.norm(moving['upper'][:,:,1:],axis=2).max(), r_lower+np.linalg.norm(AXES[1]-AXES[0]))
    # Every point is at most this distance from the nearest sampled point. An expansion
    # of the HEPA box in both Y and Z proves clearance also between sampled poses.
    drift=(max_rates[0]*r_upper+max_rates[1]*r_lower)/(2*(SAMPLES-1))
    hepa_hi=hepa.reshape(-1,3).max(axis=0)
    min_gap=np.full(2,np.inf)
    for t in np.linspace(0,1,SAMPLES):
        a,beta=[np.interp(t,*tracks[k]) for k in (up,lo)]
        upper=translate(AXES[0])@rotate_x(a)
        lower=upper@translate(AXES[1]-AXES[0])@rotate_x(beta)
        matrices={'upper':upper,'lower':lower}
        for key,test in tests.items():
            if key[0]=='upperPane':
                test.GetTransform(0).SetMatrix(upper.ravel());test.GetTransform(1).SetMatrix(lower.ravel())
            else:
                test.GetTransform(1).SetMatrix(matrices[key[1]].ravel())
            test.Update()
            if test.GetNumberOfContacts():raise ValueError(f'Unexpected collision {key} at {t:.3f}')
        for name,tris in moving.items():
            m=matrices[name]
            placed=tris@m[:3,:3].T+m[:3,3]
            for i,extra in enumerate([0,drift]):
                measured=min_height_behind(placed,hepa_hi[2]+extra)-hepa_hi[1]-extra
                min_gap[i]=min(min_gap[i],measured)
    if min_gap[1]<=0:raise ValueError('Insufficient continuous clearance above the HEPA bounding box')
    return {'modelSha256':sha256(body_file.read_bytes()).hexdigest(),'hepaSha256':sha256(hepa_file.read_bytes()).hexdigest(),
            'samples':SAMPLES,'checkedPairs':[' / '.join(k) for k in tests],'contacts':0,
            'hepaMaxChassisMm':(hepa_hi*1000).tolist(),'hepaMinOverflightMm':min_gap[0]*1000,
            'maxInterSampleMotionMm':drift*1000,'boundedContinuousOverflightMarginMm':min_gap[1]*1000}


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('models',type=Path);cli.add_argument('report',type=Path)
    args=cli.parse_args()
    result=verify(args.models)
    args.report.parent.mkdir(parents=True,exist_ok=True)
    args.report.write_text(json.dumps(result,indent=2)+'\n')
    print(result,flush=True)
