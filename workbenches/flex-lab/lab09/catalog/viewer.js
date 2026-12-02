import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';

const width = 480, height = 320;
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setSize(width, height);
renderer.setPixelRatio(1);
renderer.toneMapping = THREE.AgXToneMapping;
renderer.toneMappingExposure = 0.92;
renderer.outputColorSpace = THREE.SRGBColorSpace;
document.body.appendChild(renderer.domElement);
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xb8babc);
const key = new THREE.DirectionalLight(0xfffaf2, 1.35);
key.position.set(-2, 4, 3);
scene.add(key);
const fill = new THREE.DirectionalLight(0xe9f0ff, 0.55);
fill.position.set(2, 2, -3);
scene.add(fill);
const hdr = await new HDRLoader().loadAsync('/environment');
hdr.mapping = THREE.EquirectangularReflectionMapping;
const pmrem = new THREE.PMREMGenerator(renderer);
const environment = pmrem.fromEquirectangular(hdr);
scene.environment = environment.texture;
scene.environmentIntensity = 0.75;
pmrem.dispose();
hdr.dispose();
const loader = new GLTFLoader();

function fittedViews(root) {
  const bounds = new THREE.Box3().setFromObject(root);
  if (bounds.isEmpty()) throw new Error('Empty mesh bounds');
  const center = bounds.getCenter(new THREE.Vector3());
  const size = bounds.getSize(new THREE.Vector3());
  return [[0.85, 0.78, 1.35], [-0.85, 1.0, -1.35]].map(vector => {
    const direction = new THREE.Vector3(...vector).normalize();
    const eye = center.clone().addScaledVector(direction, size.length() * 2.4);
    const right = new THREE.Vector3().crossVectors(new THREE.Vector3(0,1,0), direction).normalize();
    const up = new THREE.Vector3().crossVectors(direction, right);
    const span = axis => Math.abs(axis.x * size.x) + Math.abs(axis.y * size.y) + Math.abs(axis.z * size.z);
    const half = Math.max(span(up),span(right) * height / width) * 0.55;
    return { eye: eye.toArray(), at: center.toArray(), half, far: size.length() * 5 };
  });
}

function capture(frame) {
  const aspect = width / height;
  const half = frame.half;
  const camera = half
    ? new THREE.OrthographicCamera(-half * aspect, half * aspect, half, -half, frame.far * 1e-5, frame.far)
    : new THREE.PerspectiveCamera(frame.fov, aspect, .01, 50);
  camera.position.fromArray(frame.eye);
  camera.lookAt(...frame.at);
  renderer.render(scene, camera);
  return renderer.domElement.toDataURL('image/jpeg', 0.93).split(',')[1];
}

window.captureAsset = async (id, frames) => {
  const root = (await loader.loadAsync('/model/' + id + '.glb')).scene;
  scene.add(root);
  if (!frames) {
    frames = id === 'room' ? [
      {eye:[.96,1.62,1.77],at:[-.22,1.20,-1.39],fov:55},
      {eye:[1.62,1.80,.57],at:[.61,1.37,-1.33],fov:42}
    ] : fittedViews(root);
  }
  const images = frames.map(capture);
  scene.remove(root);
  const textures = new Set(), materials = new Set(), geometries = new Set();
  root.traverse(object => {
    if (!object.isMesh) return;
    geometries.add(object.geometry);
    for (const material of [].concat(object.material)) {
      materials.add(material);
      for (const value of Object.values(material)) if (value?.isTexture) textures.add(value);
    }
  });
  for (const obj of [...textures,...materials,...geometries]) obj.dispose();
  renderer.renderLists.dispose();
  return {frames, images};
};
