import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';

const renderer = new T.WebGLRenderer({antialias:true, preserveDrawingBuffer:true});
renderer.setSize(680,318);
renderer.setPixelRatio(1);
renderer.toneMapping = T.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1;
const scene = new T.Scene();
scene.background = new T.Color(0x787b7e);

// Fixed neutral softboxes and narrow reflection cards. Nothing here enters the asset.
const studio = new T.Scene();
studio.background = new T.Color(.28,.28,.28);
function card(position, dimensions, brightness) {
  const mesh=new T.Mesh(new T.PlaneGeometry(...dimensions),new T.MeshBasicMaterial({
    color:new T.Color(brightness,brightness,brightness), toneMapped:false, side:T.DoubleSide}));
  mesh.position.fromArray(position); mesh.lookAt(0,0,0); studio.add(mesh);
}
card([-2,1.2,-.3],[2.2,1.7],3.4);
card([.8,1.3,1.6],[.4,2.1],1.9);
card([.45,.92,-2],[.85,1.7],.035);
card([-.76,.90,-1.9],[1.1,2.0],3.1);
card([-.72,-.43,-2.3],[.66,1.4],3.5);
card([1.9,0,-.4],[.65,2.6],.045);
const generator=new T.PMREMGenerator(renderer);
scene.environment=generator.fromScene(studio,.01,.05,10,{size:256}).texture;
scene.environmentIntensity=.95;
const key=new T.DirectionalLight(0xffffff,1.6); key.position.set(-1,.34,.15); scene.add(key);
const fill=new T.HemisphereLight(0xffffff,0xd9d9d9,.38); scene.add(fill);

const loader=new GLTFLoader();
window.shot=async (url,spec)=>{
  const model=(await loader.loadAsync(url)).scene;
  if(spec.isolate) model.traverse(o=>{
    if(o.isMesh)o.visible=o.name.startsWith(spec.isolate);
  });
  scene.add(model);
  const fov=30;
  const range=spec.span/(2*Math.tan(T.MathUtils.degToRad(fov/2)));
  const cam=new T.PerspectiveCamera(fov,680/318,.0003,12);
  const target=new T.Vector3(...spec.center);
  cam.position.copy(target).add(new T.Vector3(...spec.direction).normalize().multiplyScalar(range));
  cam.up.fromArray(spec.up || [0,1,0]);cam.lookAt(target);
  renderer.render(scene,cam);
  const result=renderer.domElement.toDataURL('image/png').split(',')[1];
  scene.remove(model);
  const material=new Set(), texture=new Set();
  model.traverse(o=>{if(o.isMesh){o.geometry.dispose();for(const m of [].concat(o.material))material.add(m);}});
  for(const m of material){for(const t of Object.values(m))if(t?.isTexture)texture.add(t);m.dispose();}
  for(const t of texture)t.dispose();
  return result;
};
