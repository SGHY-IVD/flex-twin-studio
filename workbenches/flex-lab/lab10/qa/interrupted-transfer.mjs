import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {mkdtempSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
import {Group, Scene} from 'three';

const stage=resolve(process.argv[2]);
const tmp=mkdtempSync(resolve(tmpdir(),'flex-motion-'));
const esbuild=createRequire(resolve(stage,'package.json'))('esbuild');
await esbuild.build({entryPoints:['motion','transfer'].map(n=>resolve(stage,'ui',n+'.js')),
                     outdir:tmp,outExtension:{'.js':'.mjs'},format:'esm',bundle:true,platform:'node'});
const {createMotionPlayer}=await import(pathToFileURL(resolve(tmp,'motion.mjs')));
const {transferPreview}=await import(pathToFileURL(resolve(tmp,'transfer.mjs')));
rmSync(tmp,{recursive:true});
const scene=new Scene(), module=new Group(), tray=new Group(), datum=new Group(), a=new Group(),b=new Group();
module.add(a,b,tray);tray.add(datum);scene.add(module);b.position.x=.16;
const spec={schemaVersion:1,initialState:{lid:'seat'},actions:[{id:'move',transfer:{},requires:{lid:'seat'},sets:{lid:'dock'}}]};
module.userData.fdt_module_motion=spec;
let valid=true,commits=0;
const events=[];
const player=createMotionPlayer({
  dirty(){},changed(){},identify(){return 'reader';},permit(){return {ok:true};},
  event(_record,_action,phase){events.push(phase);},
  resolveTransfer(){return {...transferPreview(tray,datum,a,b,()=>commits++),valid:()=>valid};}
});
player.register({scene:module,animations:[]},'reader');
const record=player.scope(module),original=tray.position.clone();
player.start(record,'move');player.tick(performance.now()+1000,scene);
assert.ok(tray.position.distanceTo(original)>.001);
valid=false;player.tick(performance.now()+1200,scene);
assert.equal(record.state.lid,'seat');assert.equal(commits,0);assert.ok(tray.position.distanceTo(original)<1e-8);
assert.deepEqual(events,['start','cancel']);
valid=true;player.start(record,'move');player.tick(performance.now()+3200,scene);
assert.equal(record.state.lid,'dock');assert.equal(commits,1);assert.ok(tray.position.distanceTo(b.position)<1e-8);
console.log('Cancelled transfer restores source pose/state; retry reaches destination exactly once.');
