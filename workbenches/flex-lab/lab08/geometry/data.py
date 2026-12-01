from pathlib import Path
import json, struct, numpy as np
from scipy.spatial.transform import Rotation
TYPE={5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'}
WIDTH={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}
def load(p):
 b=Path(p).read_bytes();size=struct.unpack_from('<I',b,12)[0];return json.loads(b[20:20+size]),b[28+size:]
def array(d,b,i):
 a=d['accessors'][i];v=d['bufferViews'][a['bufferView']];dt=np.dtype(TYPE[a['componentType']]);n=WIDTH[a['type']]
 return np.ndarray((a['count'],n),dt,b,v.get('byteOffset',0)+a.get('byteOffset',0),strides=(v.get('byteStride',dt.itemsize*n),dt.itemsize))
def matrices(d):
 result={};ns=d['nodes']
 def visit(i,parent):
  n=ns[i]
  if 'matrix' in n:m=np.array(n['matrix']).reshape(4,4).T
  else:
   m=np.eye(4);m[:3,:3]=Rotation.from_quat(n.get('rotation',[0,0,0,1])).as_matrix()@np.diag(n.get('scale',[1,1,1]));m[:3,3]=n.get('translation',[0,0,0])
  result[i]=parent@m
  for j in n.get('children',[]):visit(j,result[i])
 for i in d['scenes'][d.get('scene',0)]['nodes']:visit(i,np.eye(4))
 return result
def triangles(d,b,matrices_by_node=None):
 ns=d['nodes'];matrices_by_node=matrices_by_node or matrices(d)
 xyz=[];rows=[];ref=[];tags=[]
 for i,mat in matrices_by_node.items():
  n=ns[i]
  if 'mesh' not in n:continue
  mi=n['mesh'];m=d['meshes'][mi]
  for pi,p in enumerate(m['primitives']):
   if p.get('mode',4)!=4:continue
   v=array(d,b,p['attributes']['POSITION']).astype('d');v=(v@mat[:3,:3].T+mat[:3,3])*1000
   indices=(array(d,b,p['indices']).ravel() if 'indices' in p else np.arange(len(v))).reshape(-1,3)
   tag=len(tags);tags.append((i,mi,pi,n['name'],d['materials'][p['material']]['name'] if 'material' in p else ''))
   xyz.append(v[indices]);ref.append(np.arange(len(indices),dtype='i'));rows.append(np.full(len(indices),tag,'i'))
 return (np.concatenate(xyz),np.concatenate(rows),np.concatenate(ref),tags) if rows else (np.empty((0,3,3)),np.empty(0,'i'),np.empty(0,'i'),[])
