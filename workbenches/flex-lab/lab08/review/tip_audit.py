"""Sample D1 rim and aperture contrast at exported 96 physical entry anchors."""
from pathlib import Path
import json,sys
import numpy as np
from scipy import ndimage
from PIL import Image
D=Path(__file__).resolve().parent
poses=json.loads((D/'shots.json').read_text())
def read(path):
    pose=poses['tips'];p=np.asarray(Image.open(path).convert('RGB'),dtype=float);h,w=p.shape[:2]
    lum=p@np.array([.2126,.7152,.0722]);eye=np.array(pose['eye']);v=np.array(pose['target'])-eye;v/=np.linalg.norm(v)
    right=np.cross(v,[0,1,0]);right/=np.linalg.norm(right);up=np.cross(right,v);fl=h/2/np.tan(np.radians(pose['fov'])/2)
    # D1 origin, first tip entry position and nine-millimetre pitch from GLB anchors.
    x,z=np.meshgrid(.307788+.01438+np.arange(12)*.009,-1.02981249-.07438+np.arange(8)*.009)
    def sample(r):
        a=np.arange(24)/24*(2*np.pi)
        xx=x[...,None]+r*np.cos(a);zz=z[...,None]+r*np.sin(a)
        pts=np.stack((xx,np.full_like(xx,1.149),zz),axis=-1)-eye
        sx=w*.5+fl*(pts@right)/(pts@v)-.5;sy=h*.5-fl*(pts@up)/(pts@v)-.5
        return ndimage.map_coordinates(lum,(sy,sx),order=1).mean(axis=2)
    rim=sample(.00335);inner=sample(.00115);delta=rim-inner
    return {'median_rim_minus_aperture_8bit':round(float(np.median(delta)),3),'median_rim_8bit':round(float(np.median(rim)),3),'median_aperture_8bit':round(float(np.median(inner)),3),'rims_over_8_levels_contrast':int((delta>8).sum()),'sample_count':96}
if __name__=='__main__':
    out={sub:read(D/sub/'tips.png') for sub in sys.argv[1:]};print(json.dumps(out,indent=2))
