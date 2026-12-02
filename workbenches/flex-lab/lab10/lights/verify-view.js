// Offline test harness. It uses the product's material adapter and untouched GLB loader.
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {installVisualLights} from './visual-lights.js';
import {profiles,sample} from './profiles.js';

const models=new Map(), loader=new GLTFLoader(), world=new T.Scene();
let closed=true, preview=null;
const mounted=[];
const app=installVisualLights({getHost:()=>models.get('robot'),rows:()=>mounted,getPreview:()=>preview,doorClosed:()=>closed,redraw:()=>{}});
const gpu=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true,alpha:false});
gpu.setSize(360,205);gpu.setPixelRatio(1);gpu.toneMapping=T.AgXToneMapping;
document.body.append(gpu.domElement);world.background=new T.Color('#b7bdc0');
world.add(new T.HemisphereLight(0xfafcfd,0xadb3ba,2.1));
const key=new T.DirectionalLight(0xfff9e9,2.0);world.add(key);
function materials(root,channel){
  const output=[];
  root.traverse(o=>{if(o.isMesh && o.material.userData.flexVisualLamp?.channel===channel)output.push(o);});
  return output;
}
function check(success,message){if(!success)throw Error(message);return message;}
async function load(id,bytes,slot){
  const gl=await loader.parseAsync(Uint8Array.from(atob(bytes),c=>c.charCodeAt(0)).buffer,'');
  models.set(id,gl.scene);if(id!=='robot')mounted.push({id,slot,object:gl.scene});app.sync();
}
function run(){
  const checks=[];
  const host=models.get('robot'),h1=models.get('heater1'),h2=models.get('heater2'),hepa=models.get('hepa');
  const paint=()=>app.tick(performance.now(),false);
  checks.push(check(app.set('robot','paused').ok && app.state('robot').status==='paused','main ribbon accepts blue pause'));
  app.set('heater1','heating');paint();
  checks.push(check(app.state('heater2').status==='idle' && materials(h1,'status')[0].material!==materials(h2,'status')[0].material,'two mounted heaters have independent state and materials'));
  window.dispatchEvent(new CustomEvent('flex:motion-state',{detail:{entityId:'temperature',actionId:'temp-control-cool',phase:'finish',object:models.get('temperature'),state:{thermal:'cooling'}}}));
  checks.push(check(app.state('temperature').status==='cooling','temperature motion drives blue target light'));
  app.set('hepa','fanOn');app.set('hepa','uvOn');paint();
  checks.push(check(app.state('hepa').uv==='on' && materials(hepa,'tube').length===4 && materials(hepa,'tube')[0].material.emissiveIntensity>0,'four glass limbs on two bulbs respond to closed-door installed UV'));
  closed=false;paint();
  checks.push(check(app.state('hepa').uv==='blocked' && app.state('hepa').fan==='on' && materials(hepa,'tube')[0].material.emissiveIntensity===0,'opening the door removes tube emission and preserves the fan'));
  checks.push(check(!app.set('hepa','uvOn').ok,'open door blocks restart'));
  closed=true;paint();
  checks.push(check(app.state('hepa').uv==='blocked','closing the door does not re-energize UV'));
  app.set('hepa','uvOn');app.set('robot','running');paint();
  checks.push(check(app.state('hepa').uv==='blocked','running host prevents UV'));
  app.set('robot','idle');
  const event=(actionId,phase,state)=>window.dispatchEvent(new CustomEvent('flex:motion-state',{detail:{entityId:'hepa',object:hepa,actionId,phase,state}}));
  event('hepa-power-off','start',{power:'on'});event('hepa-power-off','finish',{power:'off'});
  checks.push(check(app.state('hepa').fan==='off' && app.state('hepa').uv==='off' && !app.set('hepa','uvOn').ok,'power-off cancels both controls'));
  event('hepa-cover-remove','start',{power:'off'});event('hepa-cover-remove','finish',{power:'off',cover:'removed'});
  checks.push(check(!app.permitAction('hepa','hepa-power-on').ok,'missing cover blocks power restoration'));
  event('hepa-cover-install','finish',{power:'off',cover:'installed'});event('hepa-power-on','finish',{power:'on',cover:'installed'});
  checks.push(check(!app.permitAction('hepa','hepa-front-bulb-remove').ok,'powered service rejected'));
  app.set('hepa','uvOn');mounted.splice(mounted.findIndex(r=>r.id==='hepa'),1);app.sync();preview=hepa;app.sync();
  checks.push(check(app.state('hepa')===null && !app.set('preview','uvOn').ok,'detaching cancels the mounted circuit and prevents loose preview UV'));
  preview=null;mounted.push({id:'hepa',object:hepa,slot:'TOP'});app.sync();
  app.set('hepa','uvOn');app.set('hepa','uvOff');app.tick(performance.now()+2000,false);
  checks.push(check(app.state('hepa').uv==='idle','normal completion pulse returns to idle'));
  checks.push(check(sample(profiles.robot.emergency,0).level===sample(profiles.robot.emergency,330).level && sample(profiles.robot.emergency,165).level<.2 && sample(profiles.robot.success,800).complete,'triple emergency burst and finite success double blink'));
  return checks;
}
function capture(id, state,channel){
  if(id==='hepa') {
    app.set('robot','idle');
    closed=state!=='blocked';
    if(state==='blocked'){app.set(id,'uvOn');}
    else {
      const result=app.set(id,state);
      if(!result.ok)throw Error('Invalid capture '+state+': '+result.reason);
    }
  } else app.set(id,state);
  app.tick(performance.now(),false);
  const root=models.get(id);world.add(root);world.updateMatrixWorld(true);
  let refs=materials(root,channel);
  if(channel==='tube')refs=refs.slice(0,2);
  if(id==='hepa' && channel==='uv')refs=refs.concat(materials(root,'fan'));
  const box=new T.Box3(),v=new T.Vector3();
  for(const o of refs){o.geometry.computeBoundingBox();box.union(o.geometry.boundingBox.clone().applyMatrix4(o.matrixWorld));}
  const target=box.getCenter(new T.Vector3()),bsize=box.getSize(v).clone(),body=new T.Box3().setFromObject(root,true);
  const dir=target.clone().sub(body.getCenter(new T.Vector3())).normalize();
  if(id==='robot')dir.set(.07,.25,1).normalize();
  if(id==='hepa' && channel==='uv')dir.set(.11,.13,1).normalize();
  if(channel==='tube')dir.set(.04,-1,.18).normalize();
  if(id==='heater1' || id==='temperature')dir.y=Math.max(.72,dir.y);
  dir.normalize();
  const width=Math.max(.018,bsize.x,bsize.y,bsize.z)*(channel==='tube'?1.23:1.75), h=width*205/360;
  const cam=new T.OrthographicCamera(-width/2,width/2,h/2,-h/2,.0001,4);
  cam.position.copy(target).addScaledVector(dir,1.2);cam.lookAt(target);
  key.position.copy(cam.position).add(new T.Vector3(.1,.3,.2));world.add(key.target);key.target.position.copy(target);
  gpu.render(world,cam);const png=gpu.domElement.toDataURL('image/png');world.remove(root);
  return png.slice(png.indexOf(',')+1);
}
window.testLights={load,run,capture};
