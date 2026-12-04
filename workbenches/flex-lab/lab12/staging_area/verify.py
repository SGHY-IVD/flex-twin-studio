"""Independent check of installed work-region anchors against fixed official deck data."""
from pathlib import Path
import hashlib,json,sys
import numpy as np
P=Path(__file__).resolve().parent
REPO=P.parents[3]
L=REPO/'workbenches/flex-lab/lab12'
sys.path.insert(0,str(L/'bare_host'))
from review import metrics
from verify import ray_heights,check_registration
from shaker_glb import read,worlds,locate,values
deck=REPO/'shared-data/deck/definitions/5/ot3_standard.json'
data=json.loads(deck.read_text())
fixture=next(f for f in data['cutoutFixtures'] if f['id']=='stagingAreaRightSlot')
cutouts={r['id']:r['position'] for r in data['locations']['cutouts']}
areas={r['id']:r for r in data['locations']['addressableAreas']}
pat=json.loads((L/'bare_host/QA/receiver-pattern.json').read_text())['axesInBodyLocalXZMm']
pat=np.array(pat)
def native_to_scene(x):return np.asarray(x,float)[[0,2,1]]*[1,1,-1]
def scene_to_native(x):return np.asarray(x,float)[[0,2,1]]*[1,-1,1]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def triangles(d,b,node):
 idx=locate(d,node);M=worlds(d)[idx]
 return np.concatenate([((values(d,b,p['attributes']['POSITION'])@M[:3,:3].T+M[:3,3])*1000)[values(d,b,p['indices']).reshape(-1,3)] for p in d['meshes'][d['nodes'][idx]['mesh']]['primitives']])
out={'asset':'Flex standard right-side staging plate','version':'R4','scope':'digital fit and action-region registration, not physical tolerance or robot calibration','deckDefinition':str(deck.relative_to(REPO)),'sha256Deck':digest(deck),'fixture':fixture['id'],'lods':{}}
corners=['ORIGIN','FRONT_RIGHT','REAR_LEFT','OPPOSITE_CORNER','CENTER']
for lod in [0,1]:
 hp=L/f'bare_host/GLB/Flex_Bare_Host_LOD{lod}.glb'
 h,_=read(hp);ht=worlds(h);check_registration(h)
 body=ht[locate(h,'FLEX_BODY_MESH')][:3,3]*1000
 p=P/'GLB'/f'Flex_Staging_Area_R4_LOD{lod}.glb'
 d,b=read(p);wt=worlds(d)
 meshes=triangles(d,b,'FLEX_STAGING_CONTINUOUS_CARRIER')
 bearings=[]
 works=[]
 for cut,ids in fixture['providesAddressableAreas'].items():
  assert cut in fixture['mayMountTo'] and len(ids)==2
  cut_pos=np.array(cutouts[cut]);hw=ht[locate(h,cut.upper()+'_ANCHOR')]
  assert np.max(abs(hw[:3,3]*1000-native_to_scene(cut_pos)))<.001
  assert np.allclose(hw[:3,:3],np.eye(3),atol=1e-7)
  for side,area_id in zip(('WORK','STAGING'),ids):
   q=areas[area_id];u,v,z=(q['boundingBox'][k] for k in ('xDimension','yDimension','zDimension'))
   off=np.array(q['offsetFromCutoutFixture'])
   localWorld=[]
   for corner,delta in zip(corners,[(0,0,0),(u,0,0),(0,v,0),(u,v,0),(u/2,v/2,0)]):
    expected=cut_pos+off+delta
    model=wt[locate(d,f'{side}_SLOT_{corner}_ANCHOR')]
    assert np.allclose(model[:3,:3],np.eye(3),atol=1e-7)
    installed=(hw@model)[:3,3]*1000
    mm=scene_to_native(installed)
    err=float(np.linalg.norm(expected-mm,np.inf))
    assert err<.001,(cut,area_id,corner,err)
    localWorld.append({'name':corner,'expectedDeviceXYZMm':expected.tolist(),'actualDeviceXYZMm':mm.tolist(),'maxAxisErrorMm':err})
   samples=[]
   for x in (28.1,39.2,90.6,98.2):
    for y in (12.7,27.1,55.1,74.2):
     loc=native_to_scene(off+[x,y,0])
     hits=ray_heights(meshes,loc[0],loc[2])
     assert len(hits) and abs(max(hits)-loc[1])<.001,(cut,area_id,loc,hits)
     samples.append(float(max(hits)))
   works.append({'slot':area_id,'sizeMm':[u,v],'cornersAndCenter':localWorld,'surfaceProbes':len(samples)})
  one=[]
  for label in ('LEFT','RIGHT'):
   g=wt[locate(d,'DECK_INSTALL_SCREW_'+label)]
   assert np.allclose(g[:3,1],[0,1,0],atol=1e-7)
   shaft=(hw@g)[:3,3]*1000
   ax=(shaft-body)[[0,2]]
   k=int(np.argmin(np.linalg.norm(pat-ax,axis=1)))
   e=float(np.linalg.norm(pat[k]-ax))
   assert e<.001
   one.append((label,shaft,e))
  pitch=float(np.linalg.norm((one[0][1]-one[1][1])[[0,2]]))
  assert abs(pitch-237.5)<.001
  bearings.append({'cutout':cut,'pitchMm':pitch,'axisResults':[{'side':s,'deviceXYZMm':scene_to_native(p).tolist(),'receiverRadialErrorMm':x} for s,p,x in one]})
 st=metrics(p);print(lod,st,'work areas',len(works),'work anchors',sum(len(x['cornersAndCenter']) for x in works),'max anchor error',max(q['maxAxisErrorMm'] for e in works for q in e['cornersAndCenter']),'max receiver error',max(x['receiverRadialErrorMm'] for y in bearings for x in y['axisResults']))
 out['lods'][f'LOD{lod}']={'sha256':digest(p),'file':p.name,'mounts':bearings,'workAreas':works,**st}
assert out == json.loads((P/"QA/release-check.json").read_text()), "R4 release record mismatch"
