"""Measure the emitted GLBs in model space, including sightlines and moving-part clearance."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import vtk

LAB = Path(__file__).resolve().parents[3]
sys.path.insert(0,str(LAB))
from lab08.pack.build import read_glb
from lab11.wide.geometry import values
from lab12.frame_alignment.verify_fit import faces, polydata, world_matrices
from lab12.refine125.thermocycler.surface import ASSETS, CAL, MAG, TC, VENT_Y, VENT_Z, apply


def descendants(doc,index):
    yield index
    for child in doc['nodes'][index].get('children',[]):
        yield from descendants(doc,child)


def named(doc):
    return {node['name']:i for i,node in enumerate(doc['nodes'])}


def mesh_faces(doc,binary,index,world):
    return faces(doc,binary,doc['nodes'][index],world[index])


def same_contract(before,after):
    old, raw = before
    doc, binary = after
    old_world,new_world = world_matrices(old),world_matrices(doc)
    assert doc.get('animations',[]) == old.get('animations',[])
    for clip in old.get('animations',[]):
        for sampler in clip['samplers']:
            for key in ('input','output'):
                acc=sampler[key]
                assert np.array_equal(values(doc,binary,acc),values(old,raw,acc))
    for i,node in enumerate(old['nodes']):
        assert doc['nodes'][i]['name']==node['name']
        np.testing.assert_allclose(old_world[i],new_world[i],rtol=0,atol=1e-9)
    for node in doc['nodes']:
        if 'mesh' not in node:
            continue
        for p in doc['meshes'][node['mesh']]['primitives']:
            m=doc['materials'][p['material']]
            for row in [m,m.get('pbrMetallicRoughness',{})]:
                for k,t in row.items():
                    if k.endswith('Texture'):
                        assert f"TEXCOORD_{t.get('texCoord',0)}" in p['attributes'],node['name']
    return len(old['nodes'])


def accel(triangles):
    tree=vtk.vtkOBBTree()
    tree.SetDataSet(polydata(triangles))
    tree.BuildLocator()
    return tree


def depth_hits(tree,start,end):
    points=vtk.vtkPoints()
    tree.IntersectWithLine(np.asarray(start)/1000,np.asarray(end)/1000,points,None)
    return [np.array(points.GetPoint(i))*1000 for i in range(points.GetNumberOfPoints())]


def verify_vents(doc,binary,ix,world):
    core=accel(mesh_faces(doc,binary,ix['CASE_CORE_MESH'],world))
    depths=[]
    for prefix,sign in [('LEFT',-1),('RIGHT',1)]:
        edge=-42.13 if sign<0 else 129.87
        def tree(name):
            return accel(mesh_faces(doc,binary,ix[name],world))
        case = tree('CASE_'+prefix+'_PANEL_MESH')
        grille = tree(prefix+'_INTAKE_GRID_MESH')
        back = tree(prefix+'_INTAKE_RECESS_MESH')
        for col in range(15):
            for row in range(8):
                z = VENT_Z-sign*(col-7)*6.2
                y = VENT_Y+(row-3.5)*6.2
                start,end=[edge+sign*4,y,z],[edge-sign*7,y,z]
                assert all(not depth_hits(t,start,end) for t in (grille,case,core)),(prefix,row,col)
                hits=depth_hits(back,start,end)
                assert hits,(prefix,row,col)
                depth=min(abs(p[0]-edge) for p in hits)
                assert 3.3 < depth < 4.2,(prefix,row,col,depth)
                depths.append(depth)
                start[1] += 2.8
                end[1] += 2.8
                assert depth_hits(grille,start,end),(prefix,row,col,'missing web')
    return {'clear_apertures':len(depths),'backing_depth_mm':[round(min(depths),3),round(max(depths),3)]}


def track(doc,binary,clip,node):
    animation=next(a for a in doc['animations'] if a['name']==clip)
    channel=next(c for c in animation['channels'] if doc['nodes'][c['target']['node']]['name']==node)
    return values(doc,binary,animation['samplers'][channel['sampler']]['output'])


def sweep(doc,binary,ix,world):
    # At full opening the seal has already retracted. Sample both endpoints also during
    # rotation so all newly exposed pin heads are covered in either seal position.
    guard=polydata(mesh_faces(doc,binary,ix['R125_TC_FIXED_REAR_GUARD'],world))
    hinge=ix['HEATED_LID_HINGE']
    pivot=world[hinge][:3,3]
    retracted=set()
    for name in ['LID_HEATED_FACE_MESH','LID_SEAL_CARRIER_MESH','LID_SEAL_TRIM_MESH',
                 'LID_TRIM_PIN_01_MESH','LID_TRIM_PIN_02_MESH']:
        retracted.update(descendants(doc,ix[name]))
    checks=[]
    for i in descendants(doc,hinge):
        if 'mesh' not in doc['nodes'][i]:
            continue
        motion=vtk.vtkTransform()
        collision=vtk.vtkCollisionDetectionFilter()
        collision.SetInputData(0,guard)
        collision.SetTransform(0,vtk.vtkTransform())
        collision.SetInputData(1,polydata(mesh_faces(doc,binary,i,world)))
        collision.SetTransform(1,motion)
        collision.SetCollisionModeToFirstContact()
        collision.SetBoxTolerance(.000005)
        checks.append((i,motion,collision))
    count=0
    for degree in range(111):
        for i,motion,collision in checks:
            for displacement in ((0,.0014) if i in retracted else (0,)):
                motion.Identity()
                motion.Translate(*pivot)
                motion.RotateX(-degree)
                motion.Translate(0,displacement,0)
                motion.Translate(*(-pivot))
                collision.Update()
                assert not collision.GetNumberOfContacts(),(degree,doc['nodes'][i]['name'],displacement)
                count+=1
    return count


def check_cycler(before,after):
    doc,binary=after
    ix=named(doc)
    world=world_matrices(doc)
    node='CADDY_REAR_EXHAUST_DUCT_MESH'
    for key in ('POSITION','NORMAL'):
        old_mesh=before[0]['meshes'][before[0]['nodes'][ix[node]]['mesh']]['primitives'][0]
        new_mesh=doc['meshes'][doc['nodes'][ix[node]]['mesh']]['primitives'][0]
        np.testing.assert_array_equal(values(*before,old_mesh['attributes'][key]),values(doc,binary,new_mesh['attributes'][key]))
    assert doc['nodes'][ix[node]]['extras']['r124RearBraceClearance']
    for number in [1,2]:
        assert ix[f'R125_TC_EXPOSED_SEAL_PIN_{number}'] in doc['nodes'][ix[f'LID_TRIM_PIN_{number:02d}_MESH']]['children']
    lift=track(doc,binary,'R10_TC_Plate_Lift','PLATE_LIFT_MECHANISM')
    seal=track(doc,binary,'R10_TC_Lid_Open','LID_HEATED_FACE_MESH')
    q=track(doc,binary,'R10_TC_Plate_Lift','HEATED_LID_HINGE')
    np.testing.assert_allclose([(lift[:,1].max()-lift[0,1])*1000,(seal[-1,1]-seal[0,1])*1000,
                                np.degrees(2*np.arctan2(q[:,0],q[:,3])).min()],[3.5,1.4,-110],atol=.001)
    assert len(doc['nodes'][ix['PLATE_LIFT_MECHANISM']]['children']) >= 3
    envelope=[]
    for a in (0,-90):
        lid=set(descendants(doc,ix['HEATED_LID_HINGE']))
        rot=vtk.vtkTransform()
        pivot=world[ix['HEATED_LID_HINGE']][:3,3]
        rot.Translate(*pivot)
        rot.RotateX(a)
        rot.Translate(*(-pivot))
        r=np.array([[rot.GetMatrix().GetElement(j,k) for k in range(4)] for j in range(4)])
        coords=[]
        for i in descendants(doc,ix['MODULE_BODY']):
            if 'mesh' in doc['nodes'][i]:
                pts=mesh_faces(doc,binary,i,world).reshape(-1,3)
                coords.append(pts@r[:3,:3].T+r[:3,3] if i in lid else pts)
        envelope.append(np.ptp(np.vstack(coords),axis=0)[[2,0,1]]*1000)
    np.testing.assert_allclose(envelope[0],[244.95,172,170.35],atol=.03)
    assert abs(envelope[1][2]-310.1)<.1
    return {**verify_vents(doc,binary,ix,world), 'closed_LWH_mm':envelope[0].round(3).tolist(),
            'open_height_mm':round(float(envelope[1][2]),3),'guard_intersection_checks':sweep(doc,binary,ix,world)}


def check_magnet(doc,binary):
    ix=named(doc)
    rings=[i for i,n in enumerate(doc['nodes']) if n.get('extras',{}).get('fdt_role')=='passive_ring_magnet']
    assert len(rings)==96 and len({doc['nodes'][i]['mesh'] for i in rings})==1
    assert set(rings) <= set(descendants(doc,ix['SPRING_MOUNTED_BED']))
    assert ix['R125_MAGNET_PRODUCT_MARK'] not in set(descendants(doc,ix['SPRING_MOUNTED_BED']))
    prim=doc['meshes'][doc['nodes'][rings[0]]['mesh']]['primitives'][0]
    assert len(np.unique(values(doc,binary,prim['attributes']['TEXCOORD_1'])[:,0]))==3
    for anim,mm in [('Spring_bed_passive_load',-.5),('R10_Mag_Bed_Release',.5)]:
        bed=track(doc,binary,anim,'SPRING_MOUNTED_BED')
        np.testing.assert_allclose((bed[-1]-bed[0])*1000,[0,mm,0],atol=.001)
    return {'rings':len(rings),'shared_ring_meshes':1,'passive_travel_mm':.5}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline',type=Path,help='R12.4 models directory')
    parser.add_argument('candidate',type=Path,help='Patched models directory')
    parser.add_argument('--mounts',type=Path,default=LAB/'lab08/assembly/mounts.json')
    args=parser.parse_args()
    mounts=json.loads(args.mounts.read_bytes())['fixtures'][TC]
    assert mounts['at']==['B1'] and mounts['extraSlots']==mounts['hideExtraTiles']==['A1']
    vtk.vtkObject.GlobalWarningDisplayOff()
    results={}
    for aid in sorted(ASSETS):
        before=read_glb(args.baseline/(aid+'.glb'))
        after=read_glb(args.candidate/(aid+'.glb'))
        nodes=same_contract(before,after)
        doc,binary=after
        again=apply(doc,binary,aid)
        assert again[0] is doc and again[1] is binary
        if aid==TC:
            info=check_cycler(before,after)
        elif aid==MAG:
            info=check_magnet(doc,binary)
        else:
            ix=named(doc)
            assert len(doc['nodes'][ix['PROBE_TARGET_ANCHORS']]['children'])==6
            assert len(doc['nodes'][ix['WELL_ANCHORS']]['children'])==6
            info={'probe_targets':6,'well_anchors':6}
        results[aid]={'original_nodes_checked':nodes,**info}
    print(json.dumps(results,indent=2))


if __name__=='__main__':
    main()
