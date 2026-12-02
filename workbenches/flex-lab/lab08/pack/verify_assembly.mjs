import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import path from 'node:path';
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {createAssembly} from '../assembly/assembly.js';

const modelDir=path.resolve(process.argv[2] || 'lab08/patched/models'), v3=()=>new THREE.Vector3();
const close=(a,b)=>{assert.equal(a.length,b.length);a.forEach((v,i)=>assert.ok(Math.abs(v-b[i])<.000002,[a,b]));};
globalThis.self=globalThis;
async function parse(file) {
  // Keep complete real geometry, linear animations, and node hierarchy; avoid browser
  // image decoding as this test only compares geometric / kinematic quantities.
  const bin=readFileSync(file);
  const n=bin.readUInt32LE(12), g=JSON.parse(bin.toString('utf8',20,n+20));
  delete g.images;delete g.textures;delete g.samplers;delete g.extensionsRequired;
  g.materials=[{}];
  for(const m of g.meshes)for(const p of m.primitives)p.material=0;
  const data=bin.subarray(n+28);
  const j=Buffer.from(JSON.stringify(g));const jp=Buffer.alloc((j.length+3)&~3,32);j.copy(jp);
  const out=Buffer.alloc(28+jp.length+data.length);bin.copy(out,0,0,12);out.writeUInt32LE(out.length,8);out.writeUInt32LE(jp.length,12);out.write('JSON',16);jp.copy(out,20);out.writeUInt32LE(data.length,20+jp.length);out.write('BIN\0',24+jp.length);data.copy(out,28+jp.length);
  return new GLTFLoader().parseAsync(out.buffer.slice(out.byteOffset,out.byteOffset+out.byteLength),'');
}
const room=(await parse(path.join(modelDir,'room.glb'))).scene;
const loadAsset=id=>parse(path.join(modelDir,id+'.glb'));
const opts={THREE,room,loadAsset};
let a=createAssembly(opts);
const slotPos=(r)=>a.host.worldToLocal(r.object.getWorldPosition(v3())).toArray();
const orig=key=>{let found;room.traverse(o=>{if(o.userData.fdt_instance_id===key)found=o;});return found;};
const ids=(id)=>a.options(id).map(x=>x.id);
const hostPos=a.host.getWorldPosition(v3()).toArray();
assert.equal(a.list().length,5);
const temp='R03/modules/temperature_module_v2_left',adapter='R04/temperature/opentrons_96_deep_well_temp_mod_adapter',dwell='R04/core/nest_96_wellplate_2ml_deep';
const hs='R03/modules/flex_heater_shaker_module_v1_left',stack='R03/stacker/flex_stacker_gen1',chute='R03/chute/flex_waste_chute',hepa='R03/hepa/flex_hepa_uv_module',mag='R03/modules/flex_magnetic_block_v1',vac='R03/vacuum/QC/vacuum_module_v1';
assert.ok(!ids(temp).includes('D1') && ids(temp).includes('C1') && !ids(temp).includes('C3'));
const t=await a.mount(temp,'C1');close(slotPos(t),[0,0,-.107]);assert.ok(!orig('tile_0_1').visible);
const ad=await a.mount(adapter,'@'+t.id);close(slotPos(ad),[.000125,.009,-.10725]);
const well=await a.mount(dwell,'@'+ad.id);close(slotPos(well),[0,.0143,-.107]);assert.equal(a.owner(well.object.children[0]).id,well.id);
const tc='R03/modules/flex_thermocycler_module_v2';const th=await a.mount(tc,'B1');assert.ok(!orig('tile_0_3').visible&&!ids(hs).includes('A1'));a.remove(th.id);assert.ok(orig('tile_0_3').visible);
const b=await a.mount(stack,'B3');assert.deepEqual(b.clips.map(c=>c.name).sort(),['Hopper_door','Shuttle_transfer']);
assert.ok(!orig('tile_2_2').visible && !room.getObjectByName('WINDOW_R_LOWER').visible);
assert.ok(!room.getObjectByName('R07_AUX_B').visible && room.getObjectByName('R07_AUX_C').visible);
assert.ok(!ids(vac).includes('A3'));
const c=await a.mount(chute,'D3');assert.ok(!room.getObjectByName('FRONT_DOOR_CLEAR_PC_LOWER').visible);
assert.ok(room.getObjectByName('FRONT_DOOR_CLEAR_PC_UPPER').visible);
const h=await a.mount(hepa,'TOP');close(slotPos(h),[.23221,.701,-.27631]);assert.ok(!room.getObjectByName('TOP_TRANSPARENT_ACCESS_PANEL').visible);
a.remove('existing-tip_holder');assert.ok(ids(temp).includes('D1')&&!orig('tips').visible);
const snap=a.snapshot();await a.restore(snap);assert.equal(a.list().length,9);
assert.ok(a.list().some(r=>r.assetId===adapter));assert.ok(!orig('tips').visible);
a.reset();assert.equal(a.list().length,5);assert.ok(room.getObjectByName('TOP_TRANSPARENT_ACCESS_PANEL').visible && orig('tips').visible);
const mm=await a.mount(mag,'B2');assert.ok(orig('tile_1_2').visible);const md=await a.mount(dwell,'@'+mm.id);close(slotPos(md),[.164,.03534,-.214]);assert.equal(md.object.parent.name,'SPRING_MOUNTED_BED');
a.remove(mm.id);assert.ok(!a.list().some(r=>r.id===md.id));
a.remove('existing-tips');
const empty=await a.mount('R04/tips/flex_empty_tiprack_1000ul','@existing-tip_holder');
const tip='R04/tips/flex_tip_1000ul';
assert.equal(ids(tip).length,96);
const tp=await a.mount(tip,'@'+empty.id+':H12');
assert.equal(ids(tip).length,95);
assert.equal(a.options('R04/tips/flex_filter_tip_1000ul').length,95);
assert.equal(ids('R04/tips/flex_tip_50ul').length,0);
const v=await a.mount(vac,'A3');
assert.ok(!orig('tile_2_3').visible && orig('tile_2_2').visible && !ids(stack).includes('B3'));
const holder=await a.mount('R03/vacuum/common/vacuum_carboy_holder','@'+v.id);
const bottle=await a.mount('R03/vacuum/common/vacuum_waste_carboy','@'+holder.id);
close(slotPos(bottle),[-.340,-.12398,-.301]);
const double=await Promise.allSettled([a.mount(temp,'C1'),a.mount(hs,'C1')]);assert.equal(double.filter(x=>x.status==='fulfilled').length,1);
a.dispose();a=createAssembly(opts);close(a.host.getWorldPosition(v3()).toArray(),hostPos);
close(hostPos,[.30778801441192627,1.0390000343322754,-1.0298124933242798]);
const report={
 runtime:THREE.REVISION,
 passed:true,
 nominalCutouts:12,
 restoredD1WorldMetres:hostPos,
 checks:[
   'initial occupancy and temperature slot options','module/adapter/plate position','owner lookup',
   'double-width thermocycler / stock tile restoration','stacker articulated clips and side-panel ports',
   'HEPA roof and chute panel changes','snapshot restore and reset','magnetic bed parenting',
   'mount cascading removal','empty rack with 96 addressable nozzles and tip length checks',
   'vacuum counterbottle position and footprint','concurrent slot reservations','idempotent transforms'
 ]
};
const reportPath=process.argv[3];
if(reportPath)writeFileSync(reportPath,JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify(report));
