"""Denoise the native linear radiance, preserving lat-long seams and practical-light edges.
Requires NumPy and pyoidn 2.5.1.0. Run once on the freshly rendered RGBE files.
"""
from pathlib import Path
import os
if hasattr(os,'sched_getaffinity'):
    cpus=sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0,cpus[:5])
import numpy as np
import pyoidn

def read(path):
    with open(path,'rb') as f:
        while line:=f.readline():
            if line.startswith(b'-Y'):break
        _,height,_,width=line.split();h,w=int(height),int(width)
        rgbe=np.empty((h,w,4),np.uint8)
        for y in range(h):
            prefix=f.read(4)
            if prefix!=bytes((2,2,w>>8,w&255)):raise ValueError(path)
            for c in range(4):
                x=0
                while x<w:
                    n=f.read(1)[0]
                    if n>128:
                        n-=128;rgbe[y,x:x+n,c]=f.read(1)[0]
                    else:rgbe[y,x:x+n,c]=np.frombuffer(f.read(n),np.uint8)
                    x+=n
    return np.ldexp(rgbe[:,:,:3].astype(np.float32),rgbe[:,:,3:].astype(np.int32)-136)

def write(path,a):
    h,w,_=a.shape
    m=a.max(axis=2)
    _,exponent=np.frexp(m)
    scale=np.ldexp(np.ones(m.shape,np.float32),8-exponent)
    rgbe=np.empty((h,w,4),np.uint8);rgbe[:,:,:3]=np.minimum(255,a*scale[:,:,None]).astype(np.uint8)
    rgbe[:,:,3]=np.where(m<1e-30,0,np.clip(exponent+128,1,255))
    with open(path,'wb') as f:
        f.write(f'#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y {h} +X {w}\n'.encode())
        for row in rgbe:
            f.write(bytes((2,2,w>>8,w&255)))
            for c in range(4):
                data=row[:,c].tobytes()
                # RLE repeating flats; literal packets maintain full precision where pixels vary.
                i=0
                while i<w:
                    runs=1
                    while i+runs<w and runs<127 and data[i+runs]==data[i]:runs+=1
                    if runs>=4:
                        f.write(bytes((128+runs,data[i])));i+=runs;continue
                    j=i+runs
                    while j<w and j-i<124:
                        run=1
                        while j+run<w and run<4 and data[j+run]==data[j]:run+=1
                        if run>=4:break
                        j+=run
                    f.write(bytes((j-i,))+data[i:j]);i=j

def denoise(path):
    source=read(path)
    padded=np.pad(source,((0,0),(24,24),(0,0)),mode='wrap')
    result=pyoidn.denoise(np.ascontiguousarray(padded),hdr=True,filter_type='RT')[:,24:-24,:]
    # Preserve actual emitter boundaries and the HDR peak. Retain 9% raw elsewhere.
    raw_weight=.09+.91*np.clip((source.max(axis=2)-6)/4,0,1)
    out=np.maximum(result*(1-raw_weight[:,:,None])+source*raw_weight[:,:,None],0)
    write(path,out)
    actual=read(path)
    if not np.isfinite(actual).all() or actual.max()<6:raise ValueError('bad denoised probe')
    print(path.name,'luma percentiles',np.quantile(actual@[.2126,.7152,.0722],[.01,.5,.99,1]),flush=True)

if __name__=='__main__':
    for name in ('room','chamber','glass'):denoise(Path(__file__).resolve().parent/'baked'/f'{name}.hdr')
