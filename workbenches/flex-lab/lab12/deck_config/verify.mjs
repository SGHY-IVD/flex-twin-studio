// Exercise the published workbench's assembly graph with decoded GLBs and Three.js.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {createRequire} from 'node:module';
import path from 'node:path';
import {pathToFileURL} from 'node:url';

const [stage,models]=process.argv.slice(2).map(p=>path.resolve(p));
const require=createRequire(path.join(stage,'package.json'));
const three=path.resolve(path.dirname(require.resolve('three')),'..');
const THREE=await import(pathToFileURL(path.join(three,'build/three.module.js')));
const {GLTFLoader}=await import(pathToFileURL(path.join(three,'examples/jsm/loaders/GLTFLoader.js')));
const compiled=await require('esbuild').build({entryPoints:[path.join(stage,'assembly/assembly.js')],bundle:true,format:'esm',write:false});
const {createAssembly}=await import('data:text/javascript;base64,'+Buffer.from(compiled.outputFiles[0].contents).toString('base64'));
globalThis.self=globalThis;
globalThis.createImageBitmap=async()=>({width:1,height:1,close(){}});
globalThis.ProgressEvent??=class{constructor(name,data){Object.assign(this,data);}};
async function load(id) {
  const b=await readFile(path.join(models,id+'.glb'));
  return new GLTFLoader().parseAsync(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength),'');
}
const hs='R03/modules/flex_heater_shaker_module_v1_left',temp='R03/modules/temperature_module_v2_left';
const ad='R04/shaker/opentrons_96_deep_well_adapter',mag='R03/modules/flex_magnetic_block_v1';
const tc='R03/modules/flex_thermocycler_module_v2',stack='R03/stacker/flex_stacker_gen1';
const stackPlate='R03/plates/flex_stacker_deck_plate',flat='R04/core/nest_96_wellplate_200ul_flat';
const pipe200='R04/pipette/flex_96channel_200';
const room=(await load('room')).scene;
let loader=load, observerFailure=false, updates=0;
const released=new Set();
const a=createAssembly({THREE,room,loadAsset:id=>loader(id),onChange:()=>{
  updates++;if(observerFailure){observerFailure=false;throw Error('injected observer failure');}},
  releaseAsset:o=>released.add(o)});
const record=id=>a.list().find(r=>r.id===id);
const choice=(target,id)=>a.choicesFor(target).find(x=>x.assetId===id);
const snapshot=()=>structuredClone(a.snapshot());
const confirm=id=>({removeChildren:a.impact(id).children.map(r=>r.id)});
const reasons=[];
const b=await a.mount(hs,'B1'), child=await a.mount(ad,'@'+b.id);
const nested=a.options(flat).find(o=>o.parentId===child.id);
const payload=nested ? await a.mount(flat,nested.id) : null;
const elsewhere=await a.mount(stack,'B3');
const before=snapshot(), startUpdates=updates;
assert.equal(a.deckSlots().length,14);
assert.equal(a.deckSlots().find(s=>s.id==='HEAD').occupantId,'existing-head');
assert.equal(a.ports(b.id).find(p=>p.port==='work').occupantId,child.id);
assert.equal(choice({slot:'B1'},temp).replaceId,b.id);
assert.equal(choice({slot:'B2'},temp),undefined);
assert(a.choicesFor({parentId:b.id,port:'work'}).every(x=>x.replaceId===child.id));
assert.deepEqual(snapshot(),before);assert.equal(updates,startUpdates);
assert.throws(()=>a.removeConfirmed(b.id),/子件/);
await assert.rejects(async()=>a.replace(b.id,temp),/子件/);
const children=confirm(b.id);assert(children.removeChildren.includes(child.id));
if(payload)assert(children.removeChildren.includes(payload.id));

loader=async id=>{if(id===temp)throw Error('injected load failure');return load(id);};
await assert.rejects(async()=>a.replace(b.id,temp,children),/injected load failure/);
assert.deepEqual(snapshot(),before);assert.equal(record(b.id),b);assert.equal(record(child.id),child);
assert.ok(b.object.parent);assert.ok(child.object.parent);assert.ok(!released.has(b.object));reasons.push('incoming GLB failed');
loader=async id=>{if(id===stackPlate)throw Error('injected helper failure');return load(id);};
const magnet=await a.mount(mag,'C3'), beforeHelper=snapshot();
await assert.rejects(async()=>a.replace(magnet.id,stack),/injected helper failure/);
assert.deepEqual(snapshot(),beforeHelper);assert.equal(record(magnet.id),magnet);
a.removeConfirmed(magnet.id);loader=load;reasons.push('helper GLB failed');

observerFailure=true;
await assert.rejects(async()=>a.replace(b.id,temp,children),/injected observer failure/);
assert.deepEqual(snapshot(),before);assert.equal(record(b.id),b);assert.equal(record(child.id),child);
assert.equal(a.owner(child.object),child);assert.ok(!released.has(child.object));reasons.push('post-attach observer failed');
const taken=await a.mount(mag,'A1');
assert.ok(!choice({slot:'B1'},tc));a.removeConfirmed(taken.id);
let resume, started;
const pending=new Promise(r=>started=r), gate=new Promise(r=>resume=r);
loader=async id=>{if(id===temp){started();await gate;}return load(id);};
const stale=a.replace(b.id,temp,children);await pending;
assert.equal(record(b.id),b);
a.remove(child.id);
const afterEdit=snapshot();resume();await assert.rejects(stale,/子件/);assert.deepEqual(snapshot(),afterEdit);
loader=load;reasons.push('children edited during preload');

const restoredChild=await a.mount(ad,'@'+b.id);
const plateBefore=a.list().find(r=>r.id==='existing-flat96');
const oldOrigin=record(b.id).object.getWorldPosition(new THREE.Vector3());
const fresh=await a.replace(b.id,temp,confirm(b.id));
assert.equal(fresh.id,b.id);assert.notEqual(fresh.object,b.object);assert.equal(record(restoredChild.id),undefined);
assert.equal(record(elsewhere.id),elsewhere);assert.equal(record('existing-flat96'),plateBefore);
assert(oldOrigin.distanceTo(fresh.object.getWorldPosition(new THREE.Vector3()))<1e-7);
assert.equal(a.owner(fresh.object),fresh);assert.equal(fresh.assetId,temp);assert(released.has(b.object));
assert(!released.has(elsewhere.object));assert(fresh.animationRoot.getObjectByName('CADDY_BASE_TRAY_MESH'));

// Same slot semantics for an installed child and a multi-slot module's secondary tile.
const oldHolder=record('existing-tip_holder'), oldTips=record('existing-tips');
const nestedTip=choice({parentId:oldHolder.id,port:'work'},'R04/tips/flex_empty_tiprack_50ul');
assert(nestedTip);
const swappedTip=await a.replace(oldTips.id,nestedTip.assetId,confirm(oldTips.id));
assert.equal(swappedTip.parentId,oldHolder.id);assert.equal(oldTips.object.visible,false);
const wells=a.ports(swappedTip.id);
assert.equal(wells.length,96);assert(wells.some(p=>p.port==='H12'));
const tipAsset='R04/tips/flex_tip_50ul';
const tipChoice=choice({parentId:swappedTip.id,port:'H12'},tipAsset);
assert.equal(tipChoice.replaceId,null);
const tip=await a.mount(tipAsset,tipChoice.targetId);
assert.equal(a.ports(swappedTip.id).find(p=>p.port==='H12').occupantId,tip.id);
const staleImpact=a.impact(swappedTip.id);
a.removeConfirmed(tip.id);
assert.throws(()=>a.removeConfirmed(swappedTip.id,{removeChildren:[],token:staleImpact.token}),/重新核对/);
const multi=await a.replace(fresh.id,tc,confirm(fresh.id));
assert.equal(a.deckSlots().find(s=>s.id==='A1').anchorSlot,'B1');
assert.equal(choice({slot:'A1'},temp).targetId,'B1');
assert.deepEqual(multi.occupied,['B1','A1']);
const head=await a.replace('existing-head',pipe200,confirm('existing-head'));
assert.notEqual(head.id,'existing-head');assert(a.snapshot().removed.includes('existing-head'));

// A fresh room should rehydrate the exact actor IDs and parent targets from v1 state.
const saved=snapshot();const a2=createAssembly({THREE,room:(await load('room')).scene,loadAsset:load});
await a2.restore(JSON.parse(JSON.stringify(saved)));
assert.deepEqual(a2.snapshot(),saved);assert(a2.list().some(r=>r.id===multi.id&&r.assetId===tc));
assert(a2.list().some(r=>r.id===swappedTip.id&&r.parentId===oldHolder.id));
// Two concurrent replacements cannot commit against the same old record.
const raced=await Promise.allSettled([a2.replace(multi.id,temp),a2.replace(multi.id,hs)]);
assert.equal(raced.filter(r=>r.status==='fulfilled').length,1);
assert.equal(raced.filter(r=>r.status==='rejected').length,1);
assert.equal(a2.list().filter(r=>!r.parentId && r.occupied.includes('B1')).length,1);
assert(a2.list().some(r=>r.id===elsewhere.id&&r.assetId===stack));
reasons.push('concurrent same-slot replacement');
const detached=await a2.mount(mag,'D3');
assert(!saved.placed.some(r=>r.id===detached.id));
const hashes={};
for(const file of ['assembly/assembly.js','assembly/deck.js','assembly/placement.js','assembly/mounts.json']) {
  hashes[file]=createHash('sha256').update(await readFile(path.join(stage,file))).digest('hex');
}
console.log(JSON.stringify({passed:true,threeRevision:THREE.REVISION,stablePlacedIds:true,savedVersion:saved.version,
  nativeSlots:a.deckSlots().length,testedTipPorts:wells.length,failureIsolation:reasons,
  multislot:multi.occupied,hydratedPlacements:saved.placed.length,stagedSHA256:hashes},null,2));
