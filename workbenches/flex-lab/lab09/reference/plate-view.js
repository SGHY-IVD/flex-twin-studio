import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const renderer = new T.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.toneMapping = T.LinearToneMapping;
renderer.toneMappingExposure = 1;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = T.PCFShadowMap;

const scene = new T.Scene();
scene.background = new T.Color(0xffffff);

// Neutral cards provide broad light and dark shapes for the polished edges to reflect.
// They are only visible to the environment map. They are never encoded in the asset.
const studio = new T.Scene();
studio.background = new T.Color(.006, .006, .006);
function addCard(position, size, radiance) {
  const card = new T.Mesh(new T.PlaneGeometry(...size), new T.MeshBasicMaterial({
    color: new T.Color(radiance, radiance, radiance), side: T.DoubleSide, toneMapped: false,
  }));
  card.position.set(...position);
  card.lookAt(0, 0, 0);
  studio.add(card);
}
addCard([-.90, 1.10, .25], [.70, 1.10], 1.70);
addCard([.75, .85, -.45], [.15, .95], 1.70);
addCard([-.90, .25, -.20], [1.20, .55], .004);
addCard([.30, .22, .92], [1.60, .55], .008);
addCard([0, -1, 0], [3, 3], .47);
const generator = new T.PMREMGenerator(renderer);
scene.environment = generator.fromScene(studio, .01, .02, 10, { size: 256 }).texture;
generator.dispose();
studio.traverse(o => { o.geometry?.dispose(); o.material?.dispose(); });
scene.environmentIntensity = .94;

const key = new T.DirectionalLight(0xffffff, 2.8);
key.position.set(.016, .22, .075);
key.target.position.set(.064, 0, -.043);
key.castShadow = true;
key.shadow.mapSize.set(1024, 1024);
Object.assign(key.shadow.camera, {left: -.10, right: .10, top: .10, bottom: -.10, near: .02, far: .50});
// WebGL uses a depth shadow map. Reduce its opacity for translucent mouldings.
key.shadow.intensity = .32;
key.shadow.bias = -.00012;
key.shadow.normalBias = .00010;
scene.add(key, key.target);

const floor = new T.Mesh(new T.PlaneGeometry(2, 2), new T.MeshStandardMaterial({
  color: 0xf0f0f0, roughness: .87, metalness: 0,
}));
floor.rotation.x = -Math.PI / 2;
floor.position.y = -.00003;
floor.receiveShadow = true;
scene.add(floor);

let root;
window.loadPlate = async (url, labels) => {
  if (root) {
    scene.remove(root);
    const materials = new Set();
    root.traverse(o => {
      o.geometry?.dispose();
      for (const material of [].concat(o.material ?? [])) materials.add(material);
    });
    for (const material of materials) {
      for (const value of Object.values(material)) if (value?.isTexture) value.dispose();
      material.dispose();
    }
  }
  root = (await new GLTFLoader().loadAsync('/' + url)).scene;
  root.traverse(o => { if (o.isMesh) o.castShadow = true; });
  scene.add(root);
  root.updateMatrixWorld(true);
  return labels.map(label => root.getObjectByName('WELL_' + label + '_TOP_ANCHOR')
    .getWorldPosition(new T.Vector3()).toArray());
};
window.takePlate = (pose, size) => {
  renderer.setSize(...size, false);
  const camera = new T.PerspectiveCamera(pose.fov, size[0] / size[1], .0003, 10);
  camera.position.fromArray(pose.eye);
  camera.up.fromArray(pose.up);
  camera.lookAt(...pose.target);
  renderer.render(scene, camera);
  return renderer.domElement.toDataURL('image/png').split(',')[1];
};
