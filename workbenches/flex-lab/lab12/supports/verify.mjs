// Run against the staged workbench with its pinned Three.js and mounting API.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {existsSync} from 'node:fs';
import {createRequire} from 'node:module';
import path from 'node:path';
import {pathToFileURL} from 'node:url';

const [stage, models, fallback=models] = process.argv.slice(2).map(x=>path.resolve(x));
const require = createRequire(path.join(stage,'package.json'));
const three = path.resolve(path.dirname(require.resolve('three')),'..');
const T = await import(pathToFileURL(path.join(three,'build/three.module.js')));
const {GLTFLoader} = await import(pathToFileURL(path.join(three,'examples/jsm/loaders/GLTFLoader.js')));
globalThis.self = globalThis;
globalThis.createImageBitmap = async()=>({width:1,height:1,close(){}});
globalThis.ProgressEvent ??= class {constructor(type,data){Object.assign(this,data);}};
const compiled = await require('esbuild').build({entryPoints:[path.join(stage,'assembly/assembly.js')],bundle:true,format:'esm',write:false});
const {createAssembly} = await import('data:text/javascript;base64,'+Buffer.from(compiled.outputFiles[0].contents).toString('base64'));
async function load(id) {
  const file=path.join(models,id+'.glb');
  const raw=await readFile(existsSync(file)?file:path.join(fallback,id+'.glb'));
  return new GLTFLoader().parseAsync(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength),'');
}
function find(root,name) {
  const node=root.getObjectByName(name);assert.ok(node,name);return node;
}
const room=(await load('room')).scene;
const assembly=createAssembly({THREE:T,room,loadAsset:load});
const surface=new T.Box3().setFromObject(find(room,'RESIN_SLAB'),true);
const deckY=assembly.host.getWorldPosition(new T.Vector3()).y;
function close(a,b,label) {assert.ok(Math.abs(a-b)<.000003,label+' '+a+' vs '+b);}
function position(o) {return o.getWorldPosition(new T.Vector3());}
function grounded(root,prefix,names) {
  root.updateWorldMatrix(true,true);
  for(const k of names) {
    const node=find(root,prefix+k), box=new T.Box3().setFromObject(node,true);
    close(box.min.y,surface.max.y,node.name);
    assert.ok(box.min.x>=surface.min.x && box.max.x<=surface.max.x &&
              box.min.z>=surface.min.z && box.max.z<=surface.max.z,node.name+' beyond bench');
  }
}
function port(id,parent,port) {
  const target=assembly.options(id).find(x=>x.parentId===parent.id&&x.port===port);assert.ok(target,port);return target.id;
}
const stack='R03/stacker/flex_stacker_gen1';
const plate='R03/plates/flex_stacker_deck_plate';
const staging='R03/plates/flex_staging_area_right_slot';
const report={machine:[],stacker:[],vacuum:[]};
close(surface.max.y,.900,'slab'); close(deckY,1.053,'deck');
grounded(assembly.host,'R12_FLEX_FOOT_',['FL','FR','RL','RR']);
for(const [i,slot] of ['D3','C3','B3','A3'].entries()) {
  const tile=position(find(assembly.host,'TILE_2_'+i));
  for(const usePlate of [false,true]) {
    const adapter=usePlate ? await assembly.mount(plate,slot) : null;
    const s=await assembly.mount(stack,adapter?port(stack,adapter,'tower'):slot);
    grounded(s.object,'SUPPORT_FOOT_',[1,2,3,4].map(x=>x+'_MESH'));
    for(const [owner,datum] of [[s.animationRoot,'DECK_MOUNT_ORIGIN_ANCHOR'],[adapter?.animationRoot||s.object,'DECK_MOUNT_ANCHOR']])
      close(position(find(owner,datum)).distanceTo(tile),0,slot+' '+datum);
    report.stacker.push(slot+(usePlate?' adapter child':' direct'));
    assembly.remove((adapter||s).id);
  }
  const wing=await assembly.mount(staging,slot);
  close(position(find(wing.animationRoot,'DECK_MOUNT_ANCHOR')).distanceTo(tile),0,'staging '+slot);
  assembly.remove(wing.id);
}
for(const variant of ['QC','v10.1.0']) {
  const vacuum=await assembly.mount('R03/vacuum/'+variant+'/vacuum_module_v1','A3');
  for(const [id,key,node] of [['vacuum_control_box','pump','PUMP_FOOT_'],['vacuum_carboy_holder','holder','CRADLE_FOOT_']]) {
    const aid='R03/vacuum/common/'+id;
    const part=await assembly.mount(aid,port(aid,vacuum,key));
    grounded(part.object,node,[0,1,2,3].map(x=>x+'_MESH'));
    report.vacuum.push(variant+' '+key);
  }
  assembly.remove(vacuum.id);
}
for(const id of ['R05/device/flex','R03/robot/flex_robot_base_deck_rim_r02']) {
  const root=(await load(id)).scene;
  for(const k of ['FL','FR','RL','RR']) {
    close(new T.Box3().setFromObject(find(root,'R12_FLEX_FOOT_'+k),true).min.y,-.153,id+' '+k);
  }
  report.machine.push(id);
}
console.log(JSON.stringify({passed:true,tableY:surface.max.y,deckY,...report},null,2));
