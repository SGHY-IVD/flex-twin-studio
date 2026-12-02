// Deterministic samples complement the real WebGL/input checks on slow software renderers.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';

const source = await readFile(new URL('arrival.js',import.meta.url),'utf8');
const {createArrival} = await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
let time = 0, reduced = false;
globalThis.window = new EventTarget();
globalThis.CustomEvent ??= class extends Event {
  constructor(type, init) {super(type);this.detail=init.detail;}
};
Object.defineProperty(globalThis,'performance',{value:{now:()=>time}});
globalThis.document = new EventTarget();
let preference;
globalThis.matchMedia = () => {
  preference = new EventTarget();
  Object.defineProperty(preference,'matches',{get:()=>reduced});
  return preference;
};

function fixture() {
  time=0;reduced=false;
  const camera = {position:{x:0,y:1.62,z:0}};
  const door = {
    changes:0,open:false,progress:0,
    toggle(){this.open=!this.open;this.changes++;},
    openForArrival(clock,start){this.toggle();this.elapsed=clock;this.start=start;},
    tick(){if(this.elapsed)this.progress=Math.min(1,(this.elapsed()-this.start)/1000);},
    releaseArrivalClock(){this.elapsed=null;}
  };
  const actor = createArrival({camera,door:()=>door,redraw:()=>{}});
  actor.arm();
  return {actor,door,camera};
}

{
  const {actor,camera,door} = fixture();
  assert.equal(camera.position.y,1.8);
  actor.start();
  const h=[];
  for (time=0;time<=760;time++) {actor.tick(time);door.tick(time);actor.observeDoor();h.push(camera.position.y);}
  assert(h.slice(1,533).every((v,i)=>v<=h[i]));
  assert(h.slice(533,647).every((v,i)=>v>=h[i+532]));
  assert(h.slice(647).every((v,i)=>v<=h[i+646]));
  assert(Math.abs(h[532]-1.62)<1e-9 && Math.abs(h[646]-1.632)<1e-9 && Math.abs(h[760]-1.62)<1e-9);
  assert(door.open);
  door.toggle();
  actor.tick(++time);actor.observeDoor();
  actor.start();actor.arm();actor.tick(3000);
  assert.equal(door.changes,2);
  assert.equal(door.open,false);
  assert.equal(actor.state().phase,'cancelled');
}
{
  const {actor,door,camera} = fixture();
  actor.start();
  door.toggle();door.toggle();
  camera.position.x=.25;camera.position.z=.14;
  for (time=0;time<=760;time+=10)actor.tick(time);
  assert.equal(actor.state().phase,'cancelled');
  assert.equal(door.changes,2);
  assert.equal(door.open,false);
  assert.deepEqual([camera.position.x,camera.position.z],[.25,.14]);
}
{
  const {actor,camera,door} = fixture();
  actor.start();
  actor.tick(250);actor.cancel();actor.start();actor.tick(900);
  assert(Math.abs(camera.position.y-1.62)<1e-9);
  assert.equal(door.changes,0);
}
{
  const {actor,door,camera} = fixture();
  actor.start();
  reduced = true;
  preference.dispatchEvent(new Event('change'));
  assert.equal(door.progress,1);
  assert(Math.abs(camera.position.y-1.62)<1e-9);
}
{
  const {actor,camera,door} = fixture();
  actor.start();
  const frames=[];
  for(time=29000;time<=174000;time+=29000) {
    actor.tick(time);door.tick(time);actor.observeDoor();
    frames.push([actor.state().elapsedMs,Number(camera.position.y.toFixed(3)),Number(door.progress.toFixed(3))]);
  }
  assert.deepEqual(frames,[[320,1.735,0],[532,1.62,0],[646,1.632,0],[980,1.62,.22],[1340,1.62,.58],[2400,1.62,1]]);
  assert.equal(actor.state().phase,'door-open');
  console.log('29-second render intervals:',JSON.stringify(frames));
}
{
  const {actor,door} = fixture();
  actor.start();
  actor.tick(320);
  document.hidden=true;
  document.dispatchEvent(new Event('visibilitychange'));
  assert.equal(door.progress,1);assert.equal(actor.state().phase,'door-open');
  document.hidden=false;
}
console.log('Verified 180 mm fall, one 12 mm bounce, handoff, human door reversal, mode exit and reduced motion');
