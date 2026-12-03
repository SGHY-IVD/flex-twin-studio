"""Check carrier datum, bore alignment, scalloped stock and unchanged module motion."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'heater_shaker_master'/'Sources'))
from shaker_glb import locate, read, values, worlds
from verify_r5_outputs import curves, image_content
from caddy_lower import MOVERS
from build_caddy import part_file


def rays(tris, axis, a, b):
    directions=[j for j in range(3) if j!=axis]
    v=tris[:,:,directions]; u=v[:,1]-v[:,0]; w=v[:,2]-v[:,0];d=np.array([a,b])-v[:,0]
    cross=lambda p,q:p[:,0]*q[:,1]-p[:,1]*q[:,0]
    det=cross(u,w); hit=np.abs(det)>1e-12
    s=cross(d,w)[hit]/det[hit]; t=cross(u,d)[hit]/det[hit]
    ok=(s>=-1e-7)&(t>=-1e-7)&(s+t<=1+1e-7)
    result=tris[hit,0,axis]+s*(tris[hit,1,axis]-tris[hit,0,axis])+t*(tris[hit,2,axis]-tris[hit,0,axis])
    return np.unique(np.round(result[ok],5))


def evaluate(reference, product):
    old,raw=read(reference);new,bin=read(product)
    w=worlds(new)
    def triangles(name):
        i=locate(new,name)
        out=[]
        for p in new['meshes'][new['nodes'][i]['mesh']]['primitives']:
            xyz=values(new,bin,p['attributes']['POSITION']).astype(float)@w[i][:3,:3].T+w[i][:3,3]
            out.append(xyz[values(new,bin,p['indices']).reshape(-1,3)]*1000.)
        return np.concatenate(out)
    original=old['nodes']
    assert new['nodes'][-1]['name']=='CADDY_DECK_SCREW_POSX_OPTIONAL'
    from interface import registered_metadata
    from deck_mount import HEAD_RADIUS, HEAD_TOP, SHANK_END
    for a,b in zip(original,new['nodes'][:-1],strict=True):
        if 'extras' in a:
            a = dict(a, extras=registered_metadata(a))
        if a['name'] in MOVERS:
            assert {k:v for k,v in a.items() if k!='translation'}=={k:v for k,v in b.items() if k!='translation'}
            np.testing.assert_allclose(np.array(b['translation'])-a['translation'],[-.0039,0,0],atol=1e-8)
        elif a['name']=='STATUS_LED_CENTER_ANCHOR':
            assert {k:v for k,v in a.items() if k not in ('translation','extras')}=={k:v for k,v in b.items() if k not in ('translation','extras')}
            assert {k:v for k,v in a['extras'].items() if k!='fdt_position_mm'}=={k:v for k,v in b['extras'].items() if k!='fdt_position_mm'}
            np.testing.assert_allclose(b['translation'],[-.01035,.00965,-.043],rtol=0,atol=2.e-9)
            metadata=[float(v) for v in b['extras']['fdt_position_mm'].split(',')]
            np.testing.assert_allclose(metadata,[-10.35,43.,9.65],atol=1.e-4)
        elif a.get('extras',{}).get('fdt_role')=='mounting_axis':
            from interface import AXES
            axis=AXES[int(a['translation'][0]>0)]
            np.testing.assert_allclose(w[locate(new,a['name'])][0,3]*1000,axis,atol=.001)
        elif a['name']=='CADDY':
            assert b['children']==a['children']+[len(original)]
        else:
            assert a==b, a['name']
    for k in ('materials','textures','samplers','extensions','scenes'):
        assert old[k]==new[k],k
    assert image_content(old,raw)==image_content(new,bin)
    ca,cb=curves(old,raw),curves(new,bin)
    assert ca.keys()==cb.keys()
    for k,(interp,tt,val) in ca.items():
        assert interp==cb[k][0] and np.array_equal(tt,cb[k][1]) and np.array_equal(val,cb[k][2]),k
    t=triangles('CADDY_LOWER_TRAY_MESH')
    center=float(rays(t,0,-51.175,-43.0001).max())
    ea=[float(rays(t,0,-51.175,z+.0001).max()) for z in (.8,-86.8)]
    assert 138.63<center<138.67 and 142.6<min(ea)<=max(ea)<143.
    stop=triangles('CADDY_INBOARD_STOP_MESH')[:,:,0].max()
    assert center-stop>.66
    result={'sha256':hashlib.sha256(product.read_bytes()).hexdigest(),'nodes':len(new['nodes']),
            'middleEndXMm':center,'postEarEdgeXMm':ea,'centerToStopMarginMm':center-stop,
            'unchangedMaterials':len(new['materials']),'unchangedImages':len(new['images']),
            'identicalAnimationChannels':len(cb),'postSections':{}}
    for k,z in [(3,.8),(4,-86.8)]:
        n=f'CADDY_STANDOFF_{k:02d}_MESH'
        p=triangles(n)
        radius=[]
        for y in (-25.,-11.3,-6.9):
            hit=rays(p,0,y,z+.00001)
            assert len(hit)==2
            radius.append(float((hit[-1]-hit[0])*.5))
        np.testing.assert_allclose(radius,[2.65,2.65,2.15],atol=.006)
        np.testing.assert_allclose(p[:,:,1].max(),-6.0,atol=1e-5)
        bore=float(rays(t,1,138.9+.00011,z+.0001).min())
        assert -51.65<bore< -51.62
        result['postSections'][n]={'axisXMm':138.9,'axisZMm':z,'radiiAtYMinus25Minus11_3Minus6_9Mm':radius,
                                    'topYMm':float(p[:,:,1].max()),'bottomCounterboreFloorYMm':bore}
    seat=np.concatenate([triangles('CADDY_TOP_FRAME_MESH'),triangles('CADDY_DECK_COUNTERSINKS_R12')])
    result['deckMounts']=[]
    from interface import AXES
    for center,direction,bolt in [(AXES[0],-1,'CADDY_DECK_SOCKET_HEADS_R12'),(AXES[1],1,'CADDY_DECK_SCREW_POSX_OPTIONAL')]:
        for outward,dz,section in [(0,.01,[]),(0,2.98,[]),(0,3.02,[-6.0,-5]),(1.91,4.97,[-6.0,-5]),(1.91,5.04,[-6.0,0])]:
            np.testing.assert_allclose(rays(seat,1,center+direction*outward,-43+dz),section,atol=.025)
        screw=triangles(bolt).reshape(-1,3)
        np.testing.assert_allclose(screw.min(0),[center-HEAD_RADIUS,SHANK_END,-43-HEAD_RADIUS],atol=.001)
        np.testing.assert_allclose(screw.max(0),[center+HEAD_RADIUS,HEAD_TOP,-43+HEAD_RADIUS],atol=.001)
        result['deckMounts'].append({'axisXMm':center,'axisZMm':-43,'boreMm':6,'mouthMm':10,'seatDepthMm':5,'headDiameterMm':8.04})
    counts={}
    for name in ('CADDY_LOWER_TRAY_MESH','CADDY_TOP_FRAME_MESH','CADDY_STANDOFF_03_MESH',
                 'CADDY_STANDOFF_04_MESH','CADDY_DECK_SCREW_POSX_OPTIONAL'):
        faces=triangles(name)
        area=np.linalg.norm(np.cross(faces[:,1]-faces[:,0],faces[:,2]-faces[:,0]),axis=1)*.5
        assert np.min(area)>1e-10,name
        counts[name]={'triangles':len(faces),'minimumAreaMm2':float(area.min())}
    result['caddySurfaceAreas']=counts
    c,_=read(part_file(product,'Caddy'))
    assert 'CADDY_DECK_SCREW_POSX_OPTIONAL' not in {n['name'] for n in c['nodes']}
    assert not c.get('animations')
    result['standaloneCaddyNodes']=len(c['nodes'])
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('reference',type=Path); p.add_argument('product',type=Path); p.add_argument('--out',type=Path)
    a=p.parse_args(); result=json.dumps(evaluate(a.reference,a.product),indent=2)
    if a.out:a.out.write_text(result+'\n')
    print(result)
