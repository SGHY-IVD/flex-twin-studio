"""Sample both exposed frame faces against the unwarped surface at mapped coordinates."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.ndimage import binary_erosion
from interface import frame_offset, registered_metadata, HARDWARE
from verify import FRAME, triangles
from shaker_glb import read, values, worlds
from verify_r5_outputs import curves

STEP = .4


def surfaces(faces, points):
    # Bin the ray origins to test only triangles crossing each 8 mm cell.
    res=np.full((2,len(points)),np.nan)
    bins, groups=np.unique(np.floor(points/8).astype(int),axis=0,return_inverse=True)
    projected=faces[:,:,[0,2]]
    low=projected.min(1);high=projected.max(1)
    for i,cell in enumerate(bins):
        ids=np.flatnonzero(groups==i)
        q=points[ids]
        selected=(low<=(cell+1)*8).all(1)&(high>=cell*8).all(1)
        t=faces[selected];xz=projected[selected]
        if not len(t):continue
        a=xz[:,1]-xz[:,0];b=xz[:,2]-xz[:,0]
        det=a[:,0]*b[:,1]-a[:,1]*b[:,0]
        valid=abs(det)>1.e-10
        if not valid.any():continue
        t,xz,a,b,det=(v[valid] for v in (t,xz,a,b,det))
        dx=q[:,None,:]-xz[None,:,0,:]
        u=(dx[:,:,0]*b[:,1]-dx[:,:,1]*b[:,0])/det
        v=(a[:,0]*dx[:,:,1]-a[:,1]*dx[:,:,0])/det
        inside=(u>=0)&(v>=0)&(u+v<=1)
        y=t[:,0,1]+u*(t[:,1,1]-t[:,0,1])+v*(t[:,2,1]-t[:,0,1])
        for row,sign in enumerate((1,-1)):
            surface=np.max(np.where(inside&(det*sign<0),sign*y,-np.inf),axis=1)
            res[row,ids]=np.where(np.isfinite(surface),sign*surface,np.nan)
    return res


def compare(original, corrected):
    before, after = read(original),read(corrected)
    old,new=before[0],after[0]
    assert [n['name'] for n in old['nodes']]==[n['name'] for n in new['nodes']]
    wo,wn=worlds(old),worlds(new)
    assert old['scenes']==new['scenes'] and old['scene']==new['scene']
    for i,(a,b) in enumerate(zip(old['nodes'],new['nodes'],strict=True)):
        assert a.get('children')==b.get('children')
        if a.get('extras',{}).get('fdt_role')!='mounting_axis':
            np.testing.assert_array_equal(wo[i],wn[i])
            assert registered_metadata(a)==b.get('extras',{})
        if 'mesh' in a and a['name'] not in FRAME|HARDWARE:
            for p,q in zip(old['meshes'][a['mesh']]['primitives'],new['meshes'][b['mesh']]['primitives'],strict=True):
                np.testing.assert_array_equal(values(*before,p['indices']),values(*after,q['indices']))
                for ta,tb in zip(p.get('targets',[]),q.get('targets',[]),strict=True):
                    for key in ta:
                        np.testing.assert_array_equal(values(*before,ta[key]),values(*after,tb[key]))
                for key in p['attributes']:
                    np.testing.assert_array_equal(values(*before,p['attributes'][key]),values(*after,q['attributes'][key]))
    tracks=curves(*before);changed=curves(*after)
    assert tracks.keys()==changed.keys()
    for k,(mode,times,vals) in tracks.items():
        mode2,t2,v2=changed[k];assert mode==mode2 and np.array_equal(times,t2) and np.array_equal(vals,v2)
    names=FRAME|{'CADDY_DECK_COUNTERSINKS_R12'}
    a,b=(triangles(model,names) for model in (before,after))
    bounds=(-111.,146.) if 'Heater_Shaker' in corrected.name else (-112.,145.)
    xs=np.arange(bounds[0]+.153,bounds[1],STEP)
    zs=np.arange(-95.813,10,STEP)
    x,z=np.meshgrid(xs,zs)
    pts=np.column_stack([x.ravel(),z.ravel()])
    shifted=pts.copy();shifted[:,0]+=frame_offset(*pts.T,bounds)
    new_y=surfaces(b,shifted)
    original_y=surfaces(a,pts)
    expected=original_y
    result={}
    for i,levels in enumerate(([0.,-5.],[-3.2,-6.])):
        counts=[]
        for level in levels:
            plateau=(abs(original_y[i]-level)<.0001).reshape(x.shape)
            mask=binary_erosion(plateau,iterations=2).ravel()
            delta=abs(new_y[i]-expected[i])
            mismatch=mask&(~np.isfinite(delta)|(delta>.005))
            counts.append({'planeBeforeFitMm':level,'sampleCount':int(mask.sum()),'missed':int(mismatch.sum())})
        result[['top','underside'][i]]=counts
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('originals',type=Path);parser.add_argument('products',type=Path);parser.add_argument('report',type=Path)
    args=parser.parse_args()
    results={p.name:compare(args.originals/p.name,p) for p in sorted(args.products.glob('*LOD*.glb'))}
    args.report.write_text(json.dumps({'samplePitchMm':STEP,'edgeInsetInGridCells':2,'models':results},indent=2)+'\n')
    assert not any(c['missed'] for r in results.values() for side in r.values() for c in side),results
