"""Locate actual horizontal triangle overlaps, distinguishing near parallel, same-facing and contact pairs."""
from pathlib import Path
import ctypes as C,json,collections,sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from data import load,triangles
D=Path(__file__).resolve().parent;BASE=D.parent/'base/models'
lib=C.CDLL(str(D/'planes.so'));fun=lib.scan_planes
A=np.ctypeslib.ndpointer;fun.argtypes=[A(dtype='d',flags='C'),C.c_int,C.c_double,C.c_double,C.c_int,A(dtype='i'),A(dtype='i'),A(dtype='d'),A(dtype='d'),A(dtype='i')]
def planes(xyz,min_area=.006):
 size=131072
 while True:
  a,b,same=[np.empty(size,'i') for _ in range(3)];area,delta=[np.empty(size,'d') for _ in range(2)]
  n=fun(np.ascontiguousarray(xyz,dtype='d'),len(xyz),.025,min_area,size,a,b,area,delta,same)
  if n>=0:return (a[:n],b[:n],area[:n],delta[:n],same[:n])
  size*=2
def exact_duplicates(xyz,tag):
 # Cyclically sort each triangle's corners; include winding separately, flag internal duplicate faces.
 mm=np.rint(xyz*10000).astype('<i4')
 p=np.lexsort((mm[:,:,2],mm[:,:,1],mm[:,:,0]),axis=1);ordered=np.ascontiguousarray(np.take_along_axis(mm,p[:,:,None],axis=1))
 k=ordered.reshape(-1,9).view(np.dtype((np.void,36))).reshape(-1);sort=np.argsort(k,kind='stable');ii=np.flatnonzero(k[sort[:-1]]==k[sort[1:]]);aa=sort[ii];bb=sort[ii+1]
 va=xyz[:,1]-xyz[:,0];vb=xyz[:,2]-xyz[:,0];norm=np.cross(va,vb);attr=np.sum(norm[aa]*norm[bb],axis=-1);keep=attr>1e-8
 return aa[keep],bb[keep]
def run(path):
 d,raw=load(path)
 if 'after' in sys.argv:
  from fix import patch
  d,raw=patch(d,raw,str(path.relative_to(BASE).with_suffix('')))
 xyz,tags,local,desc=triangles(d,raw);a,b,ar,dy,sign=planes(xyz);ids=tags; pairs={}
 dsame=np.logical_and(sign==1,dy<.0003);contacts=np.logical_and(sign==0,dy<.0003);near=np.logical_and(sign==1,dy>=.0003)
 for kind,mask in [('up',dsame),('near',near),('contact',contacts)]:
  a1,a2=ids[a[mask]],ids[b[mask]];z=np.stack([np.minimum(a1,a2),np.maximum(a1,a2)],axis=1)
  if len(z)==0:continue
  unique,idx=np.unique(z,axis=0,return_inverse=True);area=np.bincount(idx,weights=ar[mask]);counts=np.bincount(idx);h=np.bincount(idx,weights=xyz[a[mask],0,1]*ar[mask])/area
  for pair,aa,c,y in zip(unique,area,counts,h):
   if aa>=.04:pairs[kind,int(pair[0]),int(pair[1])]=[round(float(aa),3),int(c),round(float(y),4)]
 aa,bb=exact_duplicates(xyz,ids);cc=collections.Counter(tuple(sorted((int(ids[i]),int(ids[j])))) for i,j in zip(aa,bb))
 return str(path.relative_to(BASE).with_suffix('')),{'triangles':len(xyz),'semantic':[(n['name'],n.get('extras',{}).get('fdt_role'),n.get('extras',{}).get('fdt_display_mode')) for n in d['nodes'] if 'mesh'in n and ('ZONE_MESH' in n['name'] or n.get('extras',{}).get('fdt_debug_only') or 'DEBUG' in n['name'])], 'pairs':[[k,desc[i][3],desc[j][3],*p] for (k,i,j),p in sorted(pairs.items(),key=lambda t:-t[1][0])], 'dups':[[desc[i][3],desc[j][3],c] for (i,j),c in cc.items()]}
if __name__=='__main__':
 with ProcessPoolExecutor(3) as pool:result=dict(pool.map(run,sorted(BASE.rglob('*.glb'))))
 (D/('scan_after.json' if 'after' in sys.argv else 'scan_before.json')).write_text(json.dumps(result,ensure_ascii=False,indent=1));print('scanned',len(result))
