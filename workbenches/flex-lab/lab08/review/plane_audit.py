"""Sample the same physical interior top-face patch during the grazing sequence."""
import json
import numpy as np
from scipy import ndimage
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
D=Path(__file__).resolve().parent
def read_sequence(directory):
    frames=sorted((D/directory/'shaker-frames').glob('*.jpg'));n=len(frames)
    if n<10:raise RuntimeError(f'Insufficient frames in {directory}')
    sampled=[];always_visible=None
    # This patch is at least 30 mm from the inboard rail and stays on the top face.
    xx,zz=np.meshgrid(np.linspace(.328,.389,75),np.linspace(-1.31,-1.266,60))
    pts=np.stack((xx,np.full_like(xx,1.05795),zz),axis=-1)
    for i,path in enumerate(frames):
        pixels=np.asarray(Image.open(path).convert('RGB'),dtype=np.float32)
        h,w=pixels.shape[:2];tt=i/(n-1);t=tt*tt*(3-2*tt)
        a=np.radians(27+53*t);tar=np.array([.372,1.050,-1.286])
        eye=np.array([tar[0]+.211*np.sin(a),1.115+(1.096-1.115)*t,tar[2]+.211*np.cos(a)])
        # Guard a 1 mm silhouette around the actual fixed inboard latch rail and D1 carrier.
        # Rays hitting their bounding volume cannot certify a view of this surface point.
        frame_visible=np.ones(pts.shape[:2],dtype=bool)
        for lo,hi in [
            ([.43678,1.05719,-1.32921],[.44164,1.07172,-1.24449]),
            ([.29353,1.03899,-1.11932],[.45005,1.17101,-1.02630])]:
            a0=(np.asarray(lo)-.001-eye)/(pts-eye);a1=(np.asarray(hi)+.001-eye)/(pts-eye)
            near=np.minimum(a0,a1).max(axis=2);far=np.maximum(a0,a1).min(axis=2)
            frame_visible&=~((far>=np.maximum(near,0))&(near<=1))
        if always_visible is None:always_visible=frame_visible
        else:always_visible&=frame_visible
        forward=tar-eye;forward/=np.linalg.norm(forward)
        right=np.cross(forward,[0,1,0]);right/=np.linalg.norm(right)
        up=np.cross(right,forward);pt=pts-eye;depth=pt@forward
        # Perspective divide, WebGL gl_FragCoord half-pixel centers.
        fl=h/(2*np.tan(np.radians(33)/2))
        x=w/2+fl*(pt@right)/depth-.5;y=h/2-fl*(pt@up)/depth-.5
        assert (x.min()>0 and x.max()<w-1 and y.min()>0 and y.max()<h-1)
        lum=pixels@np.array([.2126,.7152,.0722]);sampled.append(ndimage.map_coordinates(lum,(y,x),order=1))
    return np.stack(sampled)[:,always_visible]
def stats(v):
    d=np.abs(np.diff(v,axis=0));c=np.percentile(v,[10,90],axis=1)
    return {'frames':len(v),'visible_points_all_frames':v.shape[1],'median_per_view_p10_p90_spread_8bit':float(np.median(c[1]-c[0])),
            'fraction_of_adjacent_pixel_samples_changing_over_32_luminance_levels':float(np.mean(d>32)),
            'intervals_with_over_3pct_samples_changing_over_32':int((np.mean(d>32,axis=1)>.03).sum()),
            'max_interval_fraction_changing_over_32':float(np.mean(d>32,axis=1).max())}
s={k:stats(read_sequence(k)) for k in ['r07motion','r08motion']}
print(json.dumps(s,indent=2));(D/'plane-metrics.json').write_text(json.dumps(s,indent=2))
