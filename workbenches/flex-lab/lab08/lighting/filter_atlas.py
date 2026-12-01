"""Edge-aware indirect denoising on each padded UV chart in scene-linear light."""
import numpy as np

def filter_charts(image, manifest, padding=4):
    result=image.copy()
    for obj in manifest['objects']:
        for chart in obj['charts'].values():
            x,y=int(chart[4]-.5),int(chart[5]-.5)
            w,h=int(chart[6]+1),int(chart[7]+1)
            x0,y0=x-padding,y-padding;x1,y1=x+w+padding,y+h+padding
            source=image[y0:y1,x0:x1]
            ext=np.pad(source,((2,2),(2,2),(0,0)),mode='edge')
            total=np.zeros_like(source);norm=np.zeros(source.shape[:2],dtype=np.float32)
            luma=source@np.array([.2126,.7152,.0722],np.float32)
            denominator=(.10+.36*luma)**2
            for dy in range(-2,3):
                for dx in range(-2,3):
                    other=ext[2+dy:2+dy+source.shape[0],2+dx:2+dx+source.shape[1]]
                    difference=other@np.array([.2126,.7152,.0722],np.float32)-luma
                    weight=np.exp(-(dx*dx+dy*dy)/(2*1.12**2)-difference*difference/(2*denominator))
                    total+=other*weight[:,:,None];norm+=weight
            result[y0:y1,x0:x1]=total/norm[:,:,None]
    return result

def smooth_large_receivers(image,manifest,padding=4):
    """Broader irradiance bandwidth on architectural planes, with shadow discontinuities range-weighted."""
    result=image.copy()
    luma_weights=np.array([.2126,.7152,.0722],np.float32)
    for obj in manifest['objects']:
        name=obj['name']
        if not name.startswith(('WALL','HEADER','LEFT_WALL_SECTION','RIGHT_WALL_SECTION','SPANDREL','ACOUSTIC_TILE','VINYL_SLAB','SINK_CUTOUT','RESIN_SLAB')):continue
        for chart in obj['charts'].values():
            x,y=int(chart[4]-.5),int(chart[5]-.5)
            w,h=int(chart[6]+1),int(chart[7]+1)
            if min(w,h)<12:continue
            x0,y0=x-padding,y-padding;x1,y1=x+w+padding,y+h+padding
            source=image[y0:y1,x0:x1];radius=9
            padded=np.pad(source,((radius,radius),(radius,radius),(0,0)),mode='edge')
            luma=source@luma_weights
            guide=padded@luma_weights
            total=np.zeros_like(source);norm=np.zeros_like(luma)
            variance=2*(.16+.21*luma)**2
            for dy in range(-radius,radius+1):
                for dx in range(-radius,radius+1):
                    offset=np.s_[radius+dy:radius+dy+source.shape[0],radius+dx:radius+dx+source.shape[1]]
                    delta=guide[offset]-luma
                    weight=np.exp(-(dx*dx+dy*dy)/(2*3.8**2)-delta*delta/variance)
                    total+=padded[offset]*weight[:,:,None];norm+=weight
            result[y0:y1,x0:x1]=total/norm[:,:,None]
    return result
