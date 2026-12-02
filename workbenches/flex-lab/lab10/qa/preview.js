import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { clampedPlayer, nodeObjects } from './motion.mjs';

const renderer = new T.WebGLRenderer({ antialias: true, alpha: false, preserveDrawingBuffer: true });
renderer.setPixelRatio(1);
renderer.setSize(520, 356, false);
renderer.toneMapping = T.AgXToneMapping;
renderer.toneMappingExposure = 1.05;
document.body.append(renderer.domElement);
const scene = new T.Scene();
scene.background = new T.Color('#d3d9d8');
const room = new RoomEnvironment(),
  pmrem = new T.PMREMGenerator(renderer);
const env = pmrem.fromScene(room, 0.04);
scene.environment = env.texture;
scene.environmentIntensity = 0.65;
room.dispose();
pmrem.dispose();
const key = new T.DirectionalLight(0xfffaf0, 2.8);
key.position.set(1.2, 2.5, 2);
scene.add(key);
const camera = new T.PerspectiveCamera(35, 520 / 356, 0.0001, 50),
  loader = new GLTFLoader();
let current;
function clearModel() {
  if (!current) return;
  scene.remove(current.scene);
  const mats = new Set(),
    tex = new Set(),
    geo = new Set();
  current.scene.traverse((o) => {
    if (!o.isMesh) return;
    geo.add(o.geometry);
    for (const m of [].concat(o.material)) {
      mats.add(m);
      for (const v of Object.values(m)) if (v?.isTexture) tex.add(v);
    }
  });
  for (const t of tex) {
    t.source?.data?.close?.();
    t.dispose();
  }
  for (const m of mats) m.dispose();
  for (const g of geo) g.dispose();
  current = null;
}
function visibleCorners(roots) {
  const points = [];
  const visited = new Set();
  for (const root of roots)
    root.traverseVisible((mesh) => {
      if (!mesh.isMesh || visited.has(mesh)) return;
      visited.add(mesh);
      if ([].concat(mesh.material).every((m) => !m.visible || m.opacity === 0)) return;
      if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
      const box = mesh.geometry.boundingBox;
      const corners = [];
      for (const x of [box.min.x, box.max.x])
        for (const y of [box.min.y, box.max.y]) {
          for (const z of [box.min.z, box.max.z])
            corners.push(new T.Vector3(x, y, z).applyMatrix4(mesh.matrixWorld));
        }
      if (corners[0].distanceTo(corners[7]) > 1e-7) points.push(...corners);
    });
  return points;
}

function frame(camera, points, direction) {
  // Fit all photographed poses in this view with a single fixed perspective camera.
  const back = new T.Vector3(...direction).normalize();
  const right = new T.Vector3().crossVectors(camera.up, back).normalize();
  const up = new T.Vector3().crossVectors(back, right);
  const projected = new T.Box3();
  const basisPoint = new T.Vector3();
  for (const p of points) projected.expandByPoint(basisPoint.set(p.dot(right), p.dot(up), p.dot(back)));
  const centre = projected.getCenter(new T.Vector3());
  const at = new T.Vector3()
    .addScaledVector(right, centre.x)
    .addScaledVector(up, centre.y)
    .addScaledVector(back, centre.z);
  const ySlope = Math.tan(T.MathUtils.degToRad(camera.fov * 0.5)) * 0.88;
  const xSlope = ySlope * camera.aspect;
  let distance = 0.001;
  for (const p of points) {
    const depth = p.dot(back) - centre.z;
    distance = Math.max(
      distance,
      depth + Math.abs(p.dot(right) - centre.x) / xSlope,
      depth + Math.abs(p.dot(up) - centre.y) / ySlope,
    );
  }
  camera.position.copy(at).addScaledVector(back, distance);
  camera.lookAt(at);
  camera.near = Math.max(0.00001, distance * 0.001);
  // Keep the rest of the asset visible when framing a moving detail.
  camera.far = Math.max(5, distance + centre.z - projected.min.z + 2);
  camera.updateProjectionMatrix();
  camera.updateMatrixWorld();
}
window.flexActionProof = {
  async load() {
    clearModel();
    current = await loader.loadAsync('/asset.glb');
    scene.add(current.scene);
    return current.animations.map((c) => c.name);
  },
  panels({ clipName, phases, directions, focus, background }) {
    scene.background.set(background);
    const doc = current.parser.json;
    const index = doc.animations.findIndex((c) => c.name === clipName),
      clip = current.animations[index];
    if (!clip) throw Error('No clip ' + clipName);
    const objects = nodeObjects(current);
    const indices = [...new Set(doc.animations[index].channels.map((c) => c.target.node))];
    const targets = indices.map((i) => objects.get(i));
    const player = clampedPlayer(current.scene, clip),
      points = [],
      outputs = [];
    try {
      for (const phase of phases) {
        player.at(phase);
        for (const point of visibleCorners(focus === 'asset' ? [current.scene] : targets)) points.push(point);
      }
      if (!points.length) throw Error('No visible geometry in inspection scope');
      for (const d of directions) {
        frame(camera, points, d);
        const poses = [];
        for (const phase of phases) {
          player.at(phase);
          renderer.render(scene, camera);
          poses.push(renderer.domElement.toDataURL('image/png').split(',')[1]);
        }
        outputs.push({ direction: d, eye: camera.position.toArray(), images: poses });
      }
    } finally {
      player.dispose();
    }
    const box = new T.Box3().setFromPoints(points);
    return {
      boundsMetres: [box.min.toArray(), box.max.toArray()],
      durationSeconds: clip.duration,
      views: outputs,
    };
  },
};
