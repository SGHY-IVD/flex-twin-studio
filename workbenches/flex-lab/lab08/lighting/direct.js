// Fixtures follow the Blender light rig. Direct energy is independently calibrated for the browser's exposure.
import {Color, DirectionalLight, Group, RectAreaLight, SpotLight} from 'three';
import {RectAreaLightUniformsLib} from 'three/addons/lights/RectAreaLightUniformsLib.js';

export function roomLights(scene) {
  RectAreaLightUniformsLib.init();
  const lights=new Group();
  lights.name='Laboratory luminaires';
  scene.add(lights);
  for(const x of [-1.25,1.09]) for(const z of [.82,-.90]) {
    const panel=new RectAreaLight(new Color(1,.966,.899),3.6,.974,.207);
    panel.position.set(x,2.927,z);
    panel.rotation.x=-Math.PI/2;
    lights.add(panel);
  }
  // Only the directional part of the window light casts a dynamic shadow.
  const key=new DirectionalLight(new Color(.79,.89,1),.83);
  key.position.set(-2.72,2.14,-.1);
  key.target.position.set(.36,.97,-1.35);
  key.castShadow=true;
  key.shadow.mapSize.set(2048,2048);
  Object.assign(key.shadow.camera,{left:-3.1,right:3.1,top:2.85,bottom:-2.85,near:.12,far:8});
  key.shadow.normalBias=.00045;
  key.shadow.bias=-.00006;
  key.shadow.radius=2;
  lights.add(key,key.target);
  const windowFill=new RectAreaLight(new Color(.79,.89,1),.92,2.28,1.32);
  windowFill.position.set(-2.764,1.79,-.06);
  windowFill.rotation.y=-Math.PI/2;
  lights.add(windowFill);
  const leds=[];
  for(const x of [.166,.905]) {
    const strip=new RectAreaLight(new Color(.88,.945,1),5.0,.018,.42);
    strip.position.set(x,1.65,-1.275);
    strip.rotation.x=-Math.PI/2;
    lights.add(strip);leds.push(strip);
  }
  // A compact shadowed lobe fills in direct occlusion from the left instrument rail.
  const rail=new SpotLight(new Color(.88,.945,1),.48,1.1,.98,.70,2);
  rail.position.set(.19,1.628,-1.15);
  rail.target.position.set(.48,1.057,-1.22);
  rail.castShadow=true;
  rail.shadow.mapSize.set(1024,1024);
  rail.shadow.camera.near=.09;
  rail.shadow.bias=-.00012;
  rail.shadow.normalBias=.00015;
  lights.add(rail,rail.target);
  return {lights,leds};
}
