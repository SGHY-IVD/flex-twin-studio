"""Deterministic format/metadata finalization of the accepted R17 meshes."""
import argparse, hashlib, json, struct
from pathlib import Path
import numpy as np
from finishes import apply as approved_finishes
ROOT=Path(__file__).resolve().parents[1]
NAME="Flex_Thermocycler_GEN2_R17"
EXPECTED=["a531b51a2979e566c4274f17f48efe67b04d253deabb2daa4937c1402afe750c",
          "fe6dec9e0aacc87816d355a7db850f0e8b228b896ec568c52601d98e1617a04d"]
def read(p):
 raw=p.read_bytes();m,v,total,j,t=struct.unpack_from('<4sIIII',raw)
 assert (m,v,total,t)==(b'glTF',2,len(raw),0x4e4f534a)
 assert struct.unpack_from('<II',raw,j+20)==(len(raw)-j-28,0x004e4942)
 return json.loads(raw[20:20+j]),raw[28+j:]
def array(d,b,i):
 a=d['accessors'][i];v=d['bufferViews'][a['bufferView']]
 type={5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]
 w={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
 return np.ndarray((a['count'],w),dtype=type,buffer=b,
   offset=v.get('byteOffset',0)+a.get('byteOffset',0),strides=(v.get('byteStride',w*np.dtype(type).itemsize),np.dtype(type).itemsize))
def collect_worlds(d):
 W={}
 def m(idx,parent):
  n=d['nodes'][idx];M=np.eye(4)
  if 'matrix' in n:M=np.asarray(n['matrix']).reshape(4,4).T
  else:
   x,y,z,w=n.get('rotation',[0.,0.,0.,1.]);xx,yy,zz=x*x,y*y,z*z
   M[:3,:3]=[[1-2*(yy+zz),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(xx+zz),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(xx+yy)]]
   M[:3,:3]*=n.get('scale',[1.,1.,1.]);M[:3,3]=n.get('translation',[0.,0.,0.])
  assert idx not in W
  W[idx]=parent@M
  for child in n.get('children',[]):m(child,W[idx])
 for i in d['scenes'][d.get('scene',0)]['nodes']:m(i,np.eye(4))
 return W
def robot(p):return np.array([p[0],-p[2],p[1]])*1000.
def engine(p):return np.array([p[0],p[2],-p[1]])*.001
def cms(p):return ','.join(f'{x:.4f}' for x in p)
def worldmesh(d,b,i):
 W=collect_worlds(d)[i];P=d['meshes'][d['nodes'][i]['mesh']]['primitives']
 return np.vstack([array(d,b,p['attributes']['POSITION'])@W[:3,:3].T+W[:3,3] for p in P])
def position_under(d,idx,desired,w,parent):
 pi=parent[idx];local=np.linalg.inv(w[pi])@np.r_[desired,1.]
 d['nodes'][idx]['translation']=local[:3].tolist()
def add_animation_accessor(d,b,arr):
 a=np.array(arr,dtype='<f4');b.extend(bytes(-len(b)%4))
 bi=len(d['bufferViews']);d['bufferViews'].append(dict(buffer=0,byteOffset=len(b),byteLength=a.nbytes));b.extend(a.tobytes())
 i=len(d['accessors']);d['accessors'].append(dict(bufferView=bi,count=len(a),componentType=5126,type='VEC3',min=a.min(0).tolist(),max=a.max(0).tolist()));return i
def renumber(d,table,fields):
 src=d[table];indices=sorted({r[key] for r,key in fields});mp={v:i for i,v in enumerate(indices)}
 d[table]=[src[j] for j in indices]
 for r,key in fields:r[key]=mp[r[key]]
 return len(src)-len(indices)
def refs(obj,suf):
 if isinstance(obj,list):
  for v in obj:yield from refs(v,suf)
 if isinstance(obj,dict):
  for k,v in obj.items():
   if k.endswith(suf) and isinstance(v,dict) and 'index' in v:yield v
   else:yield from refs(v,suf)
def compact(d,b):
 N=d['nodes'];msDrop=renumber(d,'meshes',[(q,'mesh') for q in N if 'mesh' in q])
 prim=[p for m in d['meshes'] for p in m['primitives']]
 renumber(d,'materials',[(p,'material') for p in prim if 'material' in p])
 renumber(d,'textures',[(v,'index') for v in refs(d['materials'],'Texture')])
 renumber(d,'images',[(t,'source') for t in d['textures']])
 renumber(d,'samplers',[(t,'sampler') for t in d['textures'] if 'sampler' in t])
 mesh=[(p,'indices') for p in prim if 'indices' in p]+[(p['attributes'],k) for p in prim for k in p['attributes']]
 anim=[(s,k) for a in d['animations'] for s in a['samplers'] for k in ('input','output')]
 av={d['accessors'][m[k]]['bufferView'] for m,k in anim}
 mv={d['accessors'][m[k]]['bufferView'] for m,k in mesh}
 assert not (av&mv)
 removed=sum(d['bufferViews'][j].pop('target',None) is not None for j in av)
 renumber(d,'accessors',mesh+anim)
 renumber(d,'bufferViews',[(m,'bufferView') for m in [*d['accessors'],*d['images']]])
 out=bytearray()
 for v in d['bufferViews']:
  assert v['buffer']==0;a=v.get('byteOffset',0)
  out.extend(bytes(-len(out)%4));v['byteOffset']=len(out);out.extend(b[a:a+v['byteLength']])
 d['buffers'][0]['byteLength']=len(out)
 return out,dict(unreferencedMeshesRemoved=msDrop,animationBufferTargetsRepaired=removed)
def finalize(src,out,lod):
 d,data=read(src);b=bytearray(data[:d['buffers'][0]['byteLength']]);N=d['nodes'];by={n['name']:i for i,n in enumerate(N)}
 parent={c:i for i,n in enumerate(N) for c in n.get('children',[])};w=collect_worlds(d)
 root=N[by['THERMOCYCLER_MODULE_V2']]['extras']
 root.update(fdt_visual_model_version='R17',fdt_asset_revision='R17 accepted visual baseline; release data revision 1',
   fdt_authoring_status='accepted-stage-baseline',fdt_material_revision='R17 canonical Flex painted finishes',fdt_lod=lod)
 # The R10 redesign already moved the real hinge. Update only the stale
 # project-defined helper; never move the hinge itself, or any official mount.
 hinge=by['HEATED_LID_HINGE'];lid=by['LID_HINGE_ANCHOR'];face=by['LID_HEATED_FACE_CENTER_ANCHOR']
 Wface=w[face][:3,3].copy();prev=Wface.copy()
 Wface[1]=worldmesh(d,b,by['LID_HEATED_FACE_MESH'])[:,1].min()
 pivot=w[hinge][:3,3].copy();pivot[0]=w[lid][0,3]
 status=by['STATUS_LED_CENTER_ANCHOR'];button=by['LID_BUTTON_CENTER_ANCHOR']
 s=w[status][:3,3].copy();s[1]=worldmesh(d,b,by['FRONT_STATUS_DIFFUSER_MESH'])[:,1].max()
 bt=w[button][:3,3].copy();bt[1]=worldmesh(d,b,by['LID_BUTTON_FACE_MESH'])[:,1].max()
 for i,target,meaning in [(lid,pivot,'R17 mechanism pivot at rest; project-owned, not an official placement datum'),
                         (face,Wface,'R17 red rubber working face center; follows inherited pressure/retraction delta'),
                         (status,s,'visible outer plane of the R17 status diffuser'),
                         (button,bt,'visible face of the R17 lid button') ]:
  nd=N[i];ex=nd['extras'];ex['fdt_legacy_position_mm']=ex['fdt_position_mm']
  ex['fdt_position_mm']=cms(robot(target));ex['fdt_definition']=meaning
  position_under(d,i,target,w,parent)
 # Unchanged animation motion. Translate the old helper tracks by the
 # same constant in parent space, leaving all render-node curves untouched.
 delta=np.linalg.inv(w[parent[face]][:3,:3])@(Wface-prev)
 for a in d['animations']:
  for ch in a['channels']:
   if ch['target']=={'node':face,'path':'translation'}:
    s=a['samplers'][ch['sampler']];x=array(d,b,s['output']).copy()
    s['output']=add_animation_accessor(d,b,x+delta)
 area=by['DECK_INTERFACE_ANCHORS']
 for side,x in [('LEFT',-97.0),('RIGHT',140.5)]:
  p=(x,43.,0.);nd={'name':f'B1_CADDY_{side}_FASTENER_AXIS_ANCHOR','translation':engine(p).tolist(),
    'extras':dict(fdt_role='caddy_b1_fastener_axis',fdt_source='project-defined',
      fdt_units='meters_from_project_mm',fdt_position_mm=cms(p),
      fdt_definition='Project-registered standard column-1 receiver axis, at deck plane; compared to host in B1.') }
  N[area]['children'].append(len(N));N.append(nd)
 A=d['asset']['extras'];p=A['thermocyclerPhotoRefinement']
 fl=worldmesh(d,b,by['CADDY_REAR_EXHAUST_DUCT_MESH'])
 p.update(ductOutletGLTFLocalZmm=round(float(fl[:,2].min()*1000),3),functionalDatumSource='pinned official Flex deck v5 / registered B1 receivers',releaseDataRevision=1)
 f=A['thermocyclerCaddyFit'];f.update(openingRearZmm=-246.4,cornerPostReceiverEarMinZmm=-244.66,dimensionCoordinateFrame='GLTF-local-mm (+Y up, -Z rear)')
 a=A.pop('TC16CaddyFit');a['contactRecipe']=N[by['TC16_FOOTPRINT_FIXED_LOCATORS']]['extras']['TC16Contacts']+[
    N[by[f'CADDY_CLAMP_{i}_MESH']]['extras']['TC16FootContact'] for i in (1,2)]
 A['thermocyclerCaddyFit']['activeContacts']=a.pop('contactRecipe')
 A['thermocyclerCaddyFit'].update(a)
 A['thermocyclerSealConstruction']={**A.pop('TC12SealConstruction'),**A.pop('TC13SealConstruction')}
 for q in N:
  if q.get('extras',{}).pop('TC12MainHeatPadApertureOnly',None) is not None:q['extras']['TC13BlindSeat']=True
 approved_finishes(d,by)
 raw,report=compact(d,b)
 js=json.dumps(d,separators=(',',':'),ensure_ascii=True).encode();js+=b' '*(-len(js)%4);raw.extend(bytes(-len(raw)%4))
 out.write_bytes(struct.pack('<4sIIII',b'glTF',2,28+len(js)+len(raw),len(js),0x4e4f534a)+js+struct.pack('<II',len(raw),0x004e4942)+raw)
 return report
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--accepted-inputs',type=Path,required=True);p.add_argument('--out',type=Path,default=ROOT/'GLB')
 x=p.parse_args();x.out.mkdir(exist_ok=True,parents=True)
 r={}
 for lod in (0,1):
  name=f'{NAME}_LOD{lod}.glb';s=x.accepted_inputs/name
  assert hashlib.sha256(s.read_bytes()).hexdigest()==EXPECTED[lod],s
  r[f'LOD{lod}']=finalize(s,x.out/name,lod)
 print(json.dumps(r))
