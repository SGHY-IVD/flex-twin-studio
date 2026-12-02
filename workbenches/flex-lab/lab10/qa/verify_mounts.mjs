// node lab10/qa/verify_mounts.mjs STAGED_LAB08 R10_MODELS [FALLBACK_MODELS]
import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import { readFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const [stage,models,fallback] = process.argv.slice(2).map(p=>path.resolve(p));
if(!stage || !models)throw Error('Expected STAGED_LAB08 and R10_MODELS');
const require = createRequire(path.join(stage,'package.json'));
const threeDir = path.resolve(path.dirname(require.resolve('three')),'..');
const THREE = await import(pathToFileURL(path.join(threeDir,'build/three.module.js')));
const {GLTFLoader} = await import(pathToFileURL(path.join(threeDir,'examples/jsm/loaders/GLTFLoader.js')));
const compiled = await require('esbuild').build({
  entryPoints:[path.join(stage,'assembly','assembly.js')],bundle:true,format:'esm',write:false
});
const {createAssembly}=await import('data:text/javascript;base64,'+Buffer.from(compiled.outputFiles[0].contents).toString('base64'));
globalThis.self=globalThis;
// Parsing images on Node only needs a placeholder; all tested scene nodes and mesh accessors are real.
globalThis.createImageBitmap=async()=>({width:1,height:1,close(){}});
if(!globalThis.ProgressEvent)globalThis.ProgressEvent=class {constructor(name,details){Object.assign(this,details);}};
async function load(id){
  const target=path.join(models,id+'.glb');
  const raw=await readFile(existsSync(target)?target:path.join(fallback||models,id+'.glb'));
  return new GLTFLoader().parseAsync(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength),'');
}
const room=(await load('room')).scene;
const assembly=createAssembly({THREE,room,loadAsset:load});
const by=(root,name)=>{const x=root.getObjectByName(name);assert(x,name);return x;};
const position=node=>node.getWorldPosition(new THREE.Vector3());
const closePos=(a,b)=>assert.ok(a.distanceTo(b)<.000003,'distance in m '+a.distanceTo(b));
const closeMate=(child,parent,mate,anchor)=>{
  const seat=by(parent.animationRoot,anchor),actual=by(child.animationRoot,mate);
  seat.updateWorldMatrix(true,false);actual.updateWorldMatrix(true,false);
  for(let i=0;i<16;i++)assert.ok(Math.abs(seat.matrixWorld.elements[i]-actual.matrixWorld.elements[i])<.000003,anchor);
};
const install=async asset=>{const o=assembly.options(asset).find(o=>!o.parentId);assert(o,asset);return assembly.mount(asset,o.id);};
function choose(asset,parent,port){const o=assembly.options(asset).find(o=>o.parentId===parent.id&&o.port===port);assert(o,asset+' '+port);return o.id;}
function sample(root,clip,t){
  const mix=new THREE.AnimationMixer(root),action=mix.clipAction(clip);
  action.play().setLoop(THREE.LoopOnce);action.clampWhenFinished=true;
  mix.setTime(t);root.updateWorldMatrix(true,true);
  return ()=>{mix.stopAllAction();mix.uncacheRoot(root);};
}
const readerId='R03/modules/absorbance_reader_v1', lidId='R03/modules/opentrons_flex_lid_absorbance_plate_reader_module';
let reader=await install(readerId), lid=await assembly.mount(lidId,'@'+reader.id);
assert.equal(lid.port,'dock');assert.equal(assembly.options(lidId).filter(o=>o.parentId===reader.id).length,0);
closeMate(lid,reader,'LID_SEATING_ORIGIN_ANCHOR','LID_DOCK_ORIGIN_ANCHOR');
const legacy=assembly.snapshot();legacy.placed.find(r=>r.assetId===lidId).targetId='@'+reader.id;
await assembly.restore(legacy);
reader=assembly.list().find(r=>r.assetId===readerId);lid=assembly.list().find(r=>r.assetId===lidId);
assert.equal(lid.port,'dock');
assembly.movePort(lid.id,'lid-seat');
closeMate(lid,reader,'LID_SEATING_ORIGIN_ANCHOR','READER_LID_SEATED_ORIGIN_ANCHOR');
assert.equal(lid.policy.port,lid.port);const snap=assembly.snapshot();assert.equal(snap.placed.find(r=>r.assetId===lidId).targetId,'@'+reader.id+':lid-seat');
await assembly.restore(snap);
reader=assembly.list().find(r=>r.assetId===readerId);lid=assembly.list().find(r=>r.assetId===lidId);
assert.equal(lid.port,'lid-seat');closeMate(lid,reader,'LID_SEATING_ORIGIN_ANCHOR','READER_LID_SEATED_ORIGIN_ANCHOR');
const before=assembly.snapshot();assert.throws(()=>assembly.movePort(lid.id,'unknown'));assert.deepEqual(assembly.snapshot(),before);
assembly.remove(reader.id);
for(const [variant,legacyX,manifoldX,manifoldY] of [['QC',.162,.0003,.01875],['v10.1.0',.1595,0,.019]]){
  const prefix='R03/vacuum/'+variant+'/';
  const parent=await install(prefix+'vacuum_module_v1'), short=prefix+'vacuum_collar_short', tall=prefix+'vacuum_collar_tall';
  const collar=await assembly.mount(short,'@'+parent.id);
  closeMate(collar,parent,'ASSET_ORIGIN_ANCHOR','DOCK_PLACEMENT_ORIGIN_ANCHOR');
  closePos(position(collar.object),parent.object.localToWorld(new THREE.Vector3(legacyX,.020,0)));
  assert.equal(assembly.options(tall).filter(o=>o.parentId===parent.id).length,0);
  assembly.movePort(collar.id,'manifold');closeMate(collar,parent,'ASSET_ORIGIN_ANCHOR','LABWARE_PLACEMENT_ORIGIN_ANCHOR');
  closePos(position(collar.object),parent.object.localToWorld(new THREE.Vector3(manifoldX,manifoldY,0)));
  assembly.movePort(collar.id,'dock');assembly.remove(collar.id);
  const high=await assembly.mount(tall,choose(tall,parent,'manifold'));assert.equal(high.port,'manifold');
  assembly.remove(parent.id);
}
const plate='R04/core/nest_96_wellplate_200ul_flat',stacker=await install('R03/stacker/flex_stacker_gen1');
const staticPlate=await assembly.mount(plate,'@'+stacker.id);
assert.equal(staticPlate.port,'work');const home=position(staticPlate.object);
const moving=await assembly.mount(plate,choose(plate,stacker,'shuttle'));
closeMate(moving,stacker,'LABWARE_ORIGIN_ANCHOR','LABWARE_PLACEMENT_ORIGIN_ANCHOR');
const homeMoving=position(moving.object),stop=sample(stacker.animationRoot,stacker.clips.find(c=>c.name==='Shuttle_transfer'),2.0);
const travel=position(moving.object).sub(homeMoving);
assert.ok(Math.abs(travel.x-.194)<.0001 && Math.abs(travel.y-.1395)<.0001);
closeMate(moving,stacker,'LABWARE_ORIGIN_ANCHOR','LABWARE_PLACEMENT_ORIGIN_ANCHOR');closePos(home,position(staticPlate.object));
stop();assembly.remove(stacker.id);
for(const [host,child,carrier] of [
 ['R03/modules/flex_thermocycler_module_v2','R04/core/nest_96_wellplate_100ul_pcr_full_skirt','PLATE_LIFT_MECHANISM'],
 ['R03/modules/flex_heater_shaker_module_v1_left','R04/shaker/opentrons_96_pcr_adapter','SHAKER_PLATFORM'],
 ['R03/modules/flex_magnetic_block_v1','R04/core/nest_96_wellplate_2ml_deep','SPRING_MOUNTED_BED']
]){
  const parent=await install(host); const target=choose(child,parent,'work'), payload=await assembly.mount(child,target);
  const c=by(parent.animationRoot,carrier);assert.equal(payload.object.parent,c);
  const [x,y,z]=payload.policy.offset;
  closePos(position(payload.object),parent.object.localToWorld(new THREE.Vector3(x/1000,z/1000,-y/1000)));
  const start=position(payload.object);
  if(carrier==='PLATE_LIFT_MECHANISM'){
    const release=sample(parent.animationRoot,parent.clips.find(c=>c.name==='R10_TC_Plate_Lift'),1.04);
    closePos(position(payload.object),start.clone().add(new THREE.Vector3(0,.0035,0)));
    release();
  } else {
    c.position.y+=.0012;c.updateWorldMatrix(true,true);
    closePos(position(payload.object),start.clone().add(new THREE.Vector3(0,.0012,0)));
  }
  assembly.remove(parent.id);
}
assembly.dispose();
console.log('Verified reader, both vacuum variants, legacy snapshot aliases, moving Stacker/TC supports and original HS/Magnetic poses in Three.js.');
