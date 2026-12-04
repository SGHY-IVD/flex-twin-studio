"""R17 release gates: official placement, real receivers, visual and animation fidelity."""
import argparse, collections, hashlib, json, sys
from pathlib import Path
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
SRC=Path(__file__).resolve().parent
sys.path.insert(0,str(SRC))
from finalize import read,array,collect_worlds,robot,engine,worldmesh,NAME
from finishes import accepted,assignments
HOME=SRC.parent;LAB=HOME.parent;REPO=next(p for p in HOME.parents if (p/'shared-data').is_dir())
DIGITAL_MM=.001
def sha(x):return hashlib.sha256(x).hexdigest()
def xyz(m):return m[:3,3]
def get(d,n):return next(i for i,x in enumerate(d['nodes']) if x['name']==n)
def vector(x):return Vector(np.asarray(x,float).tolist())
def tree(d,b,name):
 idx=get(d,name);M=collect_worlds(d)[idx];v=[];f=[]
 for p in d['meshes'][d['nodes'][idx]['mesh']]['primitives']:
  f.extend((array(d,b,p['indices']).reshape(-1,3)+len(v)).tolist())
  v.extend(vector(q) for q in (array(d,b,p['attributes']['POSITION'])@M[:3,:3].T+M[:3,3]))
 return BVHTree.FromPolygons(v,f,all_triangles=True)
def hit(o,pos,dir,dist=.3):return o.ray_cast(vector(pos),vector(dir),dist)[0]
def mat_of(d,name,i=0):
 return d['materials'][d['meshes'][d['nodes'][get(d,name)]['mesh']]['primitives'][i]['material']]
def texture_hash(d,b,tx):
 i=d['textures'][tx['index']]['source'];v=d['bufferViews'][d['images'][i]['bufferView']]
 o=v.get('byteOffset',0);return sha(b[o:o+v['byteLength']])
def texture_signature(d,b,m):
 rec={}
 def go(q,path=''):
  if isinstance(q,dict):
   for k,v in q.items():
    if k.endswith('Texture') and isinstance(v,dict) and 'index' in v:rec[path+'/'+k]=texture_hash(d,b,v)
    else:go(v,path+'/'+k)
 go(m);return rec
def fidelity(d,b,old,bb):
 preserve=0;tex_count=0
 wn=collect_worlds(d);wo=collect_worlds(old)
 for i,n in enumerate(old['nodes']):
  assert d['nodes'][i]['name']==n['name']
  if 'mesh' not in n:continue
  np.testing.assert_array_equal(wn[i],wo[i])
  oldP=old['meshes'][n['mesh']]['primitives'];newP=d['meshes'][d['nodes'][i]['mesh']]['primitives']
  assert len(oldP)==len(newP)
  for a,c in zip(newP,oldP):
   assert set(a['attributes'])==set(c['attributes'])
   for t,i0 in a['attributes'].items():np.testing.assert_array_equal(array(d,b,i0),array(old,bb,c['attributes'][t]))
   np.testing.assert_array_equal(array(d,b,a['indices']),array(old,bb,c['indices']))
   ta=texture_signature(d,b,d['materials'][a['material']]);tc=texture_signature(old,bb,old['materials'][c['material']])
   assert ta==tc,(n['name'],ta,tc)
   preserve+=1;tex_count+=len(ta)
 for a,c in zip(d['animations'],old['animations'],strict=True):
  assert a['name']==c['name']
  for oa,ob in zip(a['channels'],c['channels'],strict=True):
   assert oa['target']==ob['target']
   sa,sb=a['samplers'][oa['sampler']],c['samplers'][ob['sampler']]
   np.testing.assert_array_equal(array(d,b,sa['input']),array(old,bb,sb['input']))
   x=array(d,b,sa['output']);y=array(old,bb,sb['output'])
   assert sa.get('interpolation','LINEAR')==sb.get('interpolation','LINEAR')
   if d['nodes'][oa['target']['node']]['name']=='LID_HEATED_FACE_CENTER_ANCHOR':
    np.testing.assert_allclose(x-x[0],y-y[0],rtol=0,atol=1e-7)
   else:np.testing.assert_array_equal(x,y)
 return dict(identicalVisiblePrimitives=preserve,identicalEmbeddedTextureBindings=tex_count,visibleActionSamplesUnchanged=True)
def geometry(d,b):
 N=d['nodes'];W=collect_worlds(d)
 assert len(W)==len(N)==len({q['name'] for q in N})
 root=d['scenes'][d.get('scene',0)]['nodes'];assert len(root)==1 and N[root[0]]['name']=='THERMOCYCLER_MODULE_V2'
 np.testing.assert_array_equal(W[root[0]],np.eye(4))
 active={n['mesh'] for n in N if 'mesh'in n};assert active==set(range(len(d['meshes'])))
 tri=0;display=0;worstNormal=0.;fins=0
 for mesh in d['meshes']:
  for p in mesh['primitives']:
   assert p.get('mode',4)==4
   a=p['attributes'];Q=array(d,b,a['POSITION']);F=array(d,b,p['indices']).reshape(-1,3)
   assert F.min()>=0 and F.max()<len(Q) and np.all(np.isfinite(Q))
   C=Q[F].astype(np.float64)
   area=np.linalg.norm(np.cross(C[:,1]-C[:,0],C[:,2]-C[:,0]),axis=1)
   assert np.all(area>0)
   n=array(d,b,a['NORMAL']);e=np.max(np.abs(np.linalg.norm(n,axis=1)-1))
   assert np.isfinite(n).all() and e<.0003,(mesh.get('name'),e)
   worstNormal=max(float(e),worstNormal);tri+=len(F);fins+=1
   assert all(np.isfinite(array(d,b,i)).all() for i in a.values())
 for n in N:
  if 'mesh'in n:display+=sum(d['accessors'][p['indices']]['count']//3 for p in d['meshes'][n['mesh']]['primitives'])
 for a in d.get('animations',[]):
  assert len({(s['target']['node'],s['target']['path']) for s in a['channels']})==len(a['channels'])
  for s in a['samplers']:
   for k in ['input','output']:assert not d['bufferViews'][d['accessors'][s[k]]['bufferView']].get('target')
   assert (np.diff(array(d,b,s['input']).ravel())>0).all()
 return dict(nodeCount=len(N),meshCount=len(active),primitives=fins,triangles=display,uniqueTriangles=tri,
   clipCount=len(d['animations']),animationClips=[a['name'] for a in d['animations']],worstNormalLengthDeviation=worstNormal,
   noInvalidIndexOrZeroArea=True,unreferencedMeshes=0)
def finishes(d,b):
 sources=accepted()
 rows=[]
 for (name,p),(family,key) in assignments().items():
  actual=mat_of(d,name,p)
  m=sources[family]['materials'][key]
  stripped=lambda a:{k:v for k,v in a['pbrMetallicRoughness'].items() if k!='baseColorTexture'}
  assert stripped(actual)==stripped(m),(name,p)
  ta=texture_signature(d,b,actual);tr=m.get('textureSha256')
  if name.startswith('TC1_TAMPER') and p==0:assert ta.get('/pbrMetallicRoughness/baseColorTexture')==tr
  if name=='TC1_SERIAL_SAMPLE' and p==0:assert ta and ta.get('/pbrMetallicRoughness/baseColorTexture')!=tr
  rows.append(dict(node=name,primitive=p,reference=family+' / '+key,parametersMatch=True,
    texture='shared-foil-art-byte-identical' if name.startswith('TC1_TAMPER') and p==0 else 'module-specific SAMPLE art retained' if name=='TC1_SERIAL_SAMPLE' and p==0 else None))
 # Existing canonical paints and textures stay in their common recipes.
 rs,rb=read(LAB/'deck_fit/GLB/Flex_Temperature_GEN2_LOD1.glb')
 for token in ('flex.paint.silver','flex.paint.black'):
  src=next(j for j in rs['materials'] if j.get('extras',{}).get('fdt_material_token')==token and j['name'] in ('MAT_FLEX_PAINT_SILVER','MAT_FLEX_PAINT_BLACK'))
  tgt=next(m for m in d['materials'] if m['name']==src['name'])
  for k in ('baseColorFactor','metallicFactor','roughnessFactor'):
   assert tgt['pbrMetallicRoughness'].get(k)==src['pbrMetallicRoughness'].get(k)
  assert texture_signature(d,b,tgt)==texture_signature(rs,rb,src),(token,texture_signature(d,b,tgt),texture_signature(rs,rb,src))
 return rows
DECK=REPO/'shared-data/deck/definitions/5/ot3_standard.json'
PCR=REPO/'shared-data/labware/definitions/2/opentrons_96_wellplate_200ul_pcr_full_skirt/4.json'
def compare(d,b,lod):
 w=collect_worlds(d);names={n['name']:i for i,n in enumerate(d['nodes'])}
 grp={'FRAME_ANCHORS','DECK_INTERFACE_ANCHORS','LABWARE_PLACEMENT_ANCHORS','MOVING_PART_ANCHORS','LID_ANCHORS','STATE_DISPLAY_ANCHORS'}
 assert grp.issubset(names)
 anchor=[]
 for n,i in names.items():
  if not n.endswith('_ANCHOR'):continue
  q=d['nodes'][i];assert 'mesh' not in q
  e=q['extras'];assert e['fdt_source'] in ('official-shared-data','official-derived-helper','project-defined')
  expect=np.array([float(x) for x in e['fdt_position_mm'].split(',')])
  error=float(np.max(abs(robot(xyz(w[i]))-expect)))
  assert error<DIGITAL_MM,(n,error)
  anchor.append(dict(node=n,source=e['fdt_source'],robotLocalMm=expect.tolist(),metadataErrorMm=error))
 deck=json.loads(DECK.read_text());plate=json.loads(PCR.read_text())
 area=next(z for z in deck['locations']['addressableAreas'] if z['id']=='thermocyclerModuleV2')
 cut={z['id']:np.array(z['position']) for z in deck['locations']['cutouts']}
 fix={z['id']:z for z in deck['cutoutFixtures']}
 assert fix['thermocyclerModuleV2Front']['mayMountTo']==['cutoutB1']
 assert fix['thermocyclerModuleV2Rear']['mayMountTo']==['cutoutA1']
 assert fix['thermocyclerModuleV2Front']['fixtureGroup']['cutoutB1']==[{'cutoutA1':'thermocyclerModuleV2Rear','cutoutB1':'thermocyclerModuleV2Front'}]
 frame={};errors=[]
 def record(name,target):
  idx=names[name];err=float(np.max(abs(robot(xyz(w[idx]))-target)))
  assert err<DIGITAL_MM,(name,err)
  frame[name]=np.array(target).tolist();errors.append(err)
 b1=cut['cutoutB1'];a1=cut['cutoutA1']
 record('ASSET_ORIGIN_ANCHOR',(0,0,0));record('FRONT_CUTOUT_MOUNT_ANCHOR',(0,0,0));record('REAR_CUTOUT_MOUNT_ANCHOR',a1-b1)
 p=np.array(area['offsetFromCutoutFixture']);sz=np.array([area['boundingBox'][k+'Dimension'] for k in ('x','y','z')])
 for k,o in [('ORIGIN',(0,0,0)),('FRONT_RIGHT',(sz[0],0,0)),('REAR_LEFT',(0,sz[1],0)),('REAR_RIGHT',(sz[0],sz[1],0))]:
  record('LABWARE_PLACEMENT_'+k+'_ANCHOR',p+o)
 dd=np.array([plate['dimensions'][k+'Dimension'] for k in ('x','y','z')])
 record('LABWARE_INTERFACE_CENTER_ANCHOR',p+[dd[0]/2.,dd[1]/2.,0])
 for k in ('A1','H12'):
  well=plate['wells'][k]
  record('BLOCK_'+k+'_GRID_REFERENCE_ANCHOR',p+[well['x'],well['y'],0])
 off=plate['stackingOffsetWithModule']['thermocyclerModuleV2']
 seat=p-np.array([off[k] for k in 'xyz'])
 record('TOUGH_PCR_V4_SEATED_ORIGIN_ANCHOR',seat)
 record('TOUGH_PCR_V4_TOP_CENTER_ANCHOR',seat+dd*[.5,.5,1.])
 ht=tree(d,b,'THERMAL_BLOCK_96_CAVITIES_MESH')
 down=Vector((0,-1,0))
 for well in plate['wells'].values():
  h=hit(ht,engine(p+[well['x'],well['y'],17.]),down)
  assert h and 1.63<h.y*1000<1.65
 x0=np.array([[-97.,43.,0],[140.5,43.,0]])
 H=json.loads((LAB/'deck_fit/QA/fit.json').read_text())
 hostrows=[]
 for hl in (0,1):
  md,mb=read(LAB/f'bare_host/GLB/Flex_Bare_Host_LOD{hl}.glb');mw=collect_worlds(md)
  for nm,ex in [('CUTOUTB1_ANCHOR',b1),('CUTOUTA1_ANCHOR',a1)]:
   i=get(md,nm);np.testing.assert_allclose(mw[i][:3,:3],np.eye(3),rtol=0,atol=1e-7)
   np.testing.assert_allclose(robot(xyz(mw[i])),ex,rtol=0,atol=DIGITAL_MM)
  mount=robot(xyz(mw[get(md,'CUTOUTB1_ANCHOR')]))
  row=H['cases'][f'Flex_Wide_Tile_Col1/hostLOD{hl}/B1']
  pair=[]
  for (side,goal,ref) in zip(('LEFT','RIGHT'),x0,row['endsByIncreasingX'],strict=True):
   n='B1_CADDY_'+side+'_FASTENER_AXIS_ANCHOR'
   record(n,goal)
   ws=worldmesh(d,b,names['TC2_B1_DECK_SOCKET_HEAD_'+side]);axis=robot((ws.min(0)+ws.max(0))/2)
   c=axis+mount
   err=max(abs(c[0]-ref['xMm']),abs(c[1]+ref['zMm']))
   assert err<DIGITAL_MM,(lod,hl,side,c,ref)
   pair.append(dict(side=side,robotXYMm=c[:2].tolist(),projectReceiverXYMm=[ref['xMm'],-ref['zMm']],errorMm=float(err)))
  hostrows.append(dict(hostLOD=hl,moduleLOD=lod,pair=pair))
 # Maintains the registered U-slot bore center and 5-mm head seat.
 c=tree(d,b,'CADDY_U_FRAME_MESH')
 for xx,delta in [(-97.,4.),(140.5,-4.)]:
  assert not hit(c,(xx*.001,.017,-.043),down,.024)
  h=hit(c,((xx+delta)*.001,.017,-.043),down,.024);assert h and abs(h.y+.005)<.000003
 return dict(anchorCount=len(anchor),anchors=anchor,requiredGroups=sorted(grp),fitCoordinates=frame,
   officialCoordinateMaxErrorMm=max(errors),catalogVsTransformMaxErrorMm=max(a['metadataErrorMm'] for a in anchor),
   B1CutoutRobotMm=b1.tolist(),A1CutoutRobotMm=a1.tolist(),workOriginB1LocalRobotMm=p.tolist(),
   workOriginDeckRobotMm=(p+b1).tolist(),workAreaSizeMm=sz.tolist(),wellGridRaysPassed=96,mountCases=hostrows)

if __name__=='__main__':
 pa=argparse.ArgumentParser();pa.add_argument('--accepted-inputs',type=Path);pa.add_argument('--report',type=Path,default=HOME/'QA/release.json')
 argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
 opt=pa.parse_args(argv)
 r=dict(status='accepted-local-digital-baseline',asset='Flex Thermocycler GEN2 + Caddy',version='R17',releaseDataRevision=1,
       approval='R17 visual baseline accepted by asset owner',defaultRuntimeLOD='LOD1',
       scope='Digital assembly, GLB and material check. Not hardware measurement, calibration or actual force validation.',
       pinnedDeck={'path':str(DECK.relative_to(REPO)),'sha256':sha(DECK.read_bytes())},
       referenceConsumable={'path':str(PCR.relative_to(REPO)),'sha256':sha(PCR.read_bytes())},
       applicationAliasReplaced=False,published=False,lods={})
 for lod in (0,1):
  p=HOME/'GLB'/f'{NAME}_LOD{lod}.glb';d,b=read(p);f=geometry(d,b);c=compare(d,b,lod)
  f['finishAssignments']=finishes(d,b)
  f['canonicalHousingPaintTextureTier']='Temperature GEN2 LOD1, both R17 detail levels retain approved resolution'
  if opt.accepted_inputs:
   o,ob=read(opt.accepted_inputs/p.name);f['acceptedAppearanceComparison']=fidelity(d,b,o,ob)
  f.update(c);f.update(bytes=p.stat().st_size,sha256=sha(p.read_bytes()),path=str(p.relative_to(HOME)))
  r['lods'][f'LOD{lod}']=f
  print(lod,f['officialCoordinateMaxErrorMm'],f['catalogVsTransformMaxErrorMm'],f['nodeCount'],f['triangles'],f['bytes'],flush=True)
 a,c=r['lods'].values()
 assert a['nodeCount']==c['nodeCount'] and a['meshCount']==c['meshCount']
 assert a['anchorCount']==c['anchorCount'] and a['fitCoordinates']==c['fitCoordinates'] and a['animationClips']==c['animationClips']
 assert a['triangles']>c['triangles'] and a['bytes']>c['bytes']
 r['pairedNodesAndAnimations']=True
 opt.report.parent.mkdir(exist_ok=True,parents=True);opt.report.write_text(json.dumps(r,indent=2)+'\n')
