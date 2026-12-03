import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';

const width = 820, height = 475;
const renderer = new T.WebGLRenderer({antialias: true, preserveDrawingBuffer: true});
renderer.setSize(width, height);
renderer.toneMapping = T.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.04;
const scene = new T.Scene();
scene.background = new T.Color(0x747f88);
const hdr = await new HDRLoader().loadAsync('/studio.hdr');
const pmrem = new T.PMREMGenerator(renderer);
hdr.mapping = T.EquirectangularReflectionMapping;
const environment = pmrem.fromEquirectangular(hdr);
scene.environment = environment.texture;
scene.environmentIntensity = .62;
hdr.dispose();
pmrem.dispose();
const key = new T.DirectionalLight(0xffffff, 2.15);
key.position.set(-1.3, 2.6, 1.9);
const fill = new T.DirectionalLight(0xeaf1ff, .92);
fill.position.set(.7, 1.15, -2);
scene.add(key, fill, new T.HemisphereLight(0xffffff, 0xa6adb1, .60));
const loader = new GLTFLoader();

window.captureHardware = async function(url, spec) {
  const gltf = await loader.loadAsync(url);
  const root = gltf.scene;
  if (spec.palette && spec.palette !== 'factory') {
    const ext = 'KHR_materials_variants';
    const parser = gltf.parser;
    const which = parser.json.extensions?.[ext]?.variants.findIndex(v=>v.extras?.fdt_palette_id===spec.palette);
    if (!(which >= 0)) throw Error('Missing exported palette ' + spec.palette);
    const jobs = [];
    root.traverse(mesh => {
      const ref = parser.associations.get(mesh);
      if (!mesh.isMesh || ref?.primitives === undefined) return;
      const pr = parser.json.meshes[ref.meshes].primitives[ref.primitives];
      const binding = pr.extensions?.[ext]?.mappings.find(m=>m.variants.includes(which));
      if (binding) jobs.push(parser.getDependency('material',binding.material).then(material=>{
        mesh.material=material;
        parser.assignFinalMaterial(mesh);
      }));
    });
    if (!jobs.length) throw Error('No exported primitive carries ' + spec.palette);
    await Promise.all(jobs);
  }
  const mask = spec.only && new RegExp(spec.only);
  root.traverse(mesh => {
    if (!mesh.isMesh || !mask) return;
    let ancestor = mesh;
    mesh.visible = false;
    while (ancestor) {
      const index = gltf.parser.associations.get(ancestor)?.nodes;
      if (index !== undefined && mask.test(gltf.parser.json.nodes[index].name)) {
        mesh.visible = true;
        break;
      }
      ancestor = ancestor.parent;
    }
  });
  scene.add(root);
  const aspect = width / height;
  const cam = new T.OrthographicCamera(-spec.span*aspect/2, spec.span*aspect/2,
    spec.span/2, -spec.span/2, .0001, 12);
  const center = new T.Vector3(...spec.center);
  cam.position.copy(center).add(new T.Vector3(...spec.dir).normalize().multiplyScalar(2));
  cam.up.fromArray(spec.up || [0,1,0]);
  cam.lookAt(center);
  renderer.render(scene, cam);
  const pixels = renderer.domElement.toDataURL('image/png').split(',')[1];
  scene.remove(root);
  const geometries = new Set(), materials = new Set(), textures = new Set();
  root.traverse(o => {
    if (!o.isMesh) return;
    geometries.add(o.geometry);
    for (const mat of [].concat(o.material)) materials.add(mat);
  });
  for (const mat of materials) {
    for (const t of Object.values(mat)) if (t?.isTexture) textures.add(t);
    mat.dispose();
  }
  for (const t of textures) t.dispose();
  for (const g of geometries) g.dispose();
  return pixels;
};
