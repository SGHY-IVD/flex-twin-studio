import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {HDRLoader} from 'three/addons/loaders/HDRLoader.js';

const WIDTH = 520, HEIGHT = 680;
const renderer = new THREE.WebGLRenderer({antialias:true, preserveDrawingBuffer:true});
renderer.setPixelRatio(1);
renderer.setSize(WIDTH, HEIGHT, false);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.AgXToneMapping;
renderer.toneMappingExposure = 0.89;
document.body.appendChild(renderer.domElement);
const scene = new THREE.Scene();
scene.background = new THREE.Color('#d4dada');
const studio = await new HDRLoader().loadAsync('/studio.hdr');
studio.mapping = THREE.EquirectangularReflectionMapping;
const pmrem = new THREE.PMREMGenerator(renderer);
const env = pmrem.fromEquirectangular(studio);
scene.environment = env.texture;
scene.environmentIntensity = 0.85;
pmrem.dispose();
studio.dispose();

const key = new THREE.DirectionalLight(0xfffaf3,1.8);
key.position.set(0.75,1.5,1.8);
const rim = new THREE.DirectionalLight(0xe8efff,0.9);
rim.position.set(-1.5,0.65,-1.15);
scene.add(key,rim);
const camera = new THREE.OrthographicCamera(-1,1,1,-1,0.005,3);
const loader = new GLTFLoader();
let model = null;
const released = root => {
  const geometries = new Set(), materials = new Set(), textures = new Set();
  root.traverse(o => {
    if (!o.isMesh) return;
    geometries.add(o.geometry);
    for (const material of [].concat(o.material)) {
      materials.add(material);
      for (const item of Object.values(material)) if (item?.isTexture) textures.add(item);
    }
  });
  for (const texture of textures) {texture.source?.data?.close?.(); texture.dispose();}
  for (const material of materials) material.dispose();
  for (const geometry of geometries) geometry.dispose();
};

window.r11Photo = {
  async load(id) {
    if (model) {scene.remove(model); released(model);}
    const gltf = await loader.loadAsync('/model/' + id);
    model = gltf.scene;
    scene.add(model);
    model.updateMatrixWorld(true);
    let triangles=0, meshes=0;
    model.traverse(o => {if(o.isMesh){meshes++;triangles+=(o.geometry.index?.count||o.geometry.attributes.position.count)/3;}});
    return {meshes,triangles,animations:gltf.animations.map(c => c.name)};
  },
  frame({target,direction,span}) {
    const centre = new THREE.Vector3(...target);
    camera.position.copy(centre).addScaledVector(new THREE.Vector3(...direction).normalize(),1);
    camera.lookAt(centre);
    camera.top=span/2; camera.bottom=-span/2;
    camera.right=span*WIDTH/HEIGHT/2; camera.left=-camera.right;
    camera.updateProjectionMatrix(); camera.updateMatrixWorld();
    renderer.render(scene,camera);
    return {image:renderer.domElement.toDataURL('image/png').split(',')[1],
            eye:camera.position.toArray(),pixelsPerMetre:HEIGHT/span,size:[WIDTH,HEIGHT]};
  }
};
