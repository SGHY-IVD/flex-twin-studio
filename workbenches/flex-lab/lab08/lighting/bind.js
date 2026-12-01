// Portable indirect lighting for fixed R08 room surfaces. Moveable objects keep the full local IBL.
import layout from './baked/surfaces.json';

const axes = [[1, 2], [0, 2], [0, 1]];
const normalizedName = value => value.replace(/[^A-Za-z0-9]/g, '').toLowerCase();
const byName = new Map(layout.objects.map(entry => [entry.instance + '/' + normalizedName(entry.name), entry]));

export async function loadDiffuseAtlas(THREE, url) {
  const texture = await new THREE.TextureLoader().loadAsync(url);
  texture.name = 'R08 Cycles room • indirect diffuse';
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.flipY = true;
  texture.channel = layout.uvChannel;
  // Each chart has 4 guard texels. Disable mipmaps so distant islands cannot bleed.
  texture.generateMipmaps = false;
  texture.minFilter = THREE.LinearFilter;
  texture.magFilter = THREE.LinearFilter;
  return texture;
}

function staticInstance(mesh) {
  let instance;
  for (let item = mesh; item; item = item.parent) {
    if (item.userData.fdt_instance_id === 'flex') return null;
    instance ??= item.userData.fdt_instance_id;
  }
  return instance;
}

function writeChannel(THREE, mesh, entry) {
  const geom = mesh.geometry.index ? mesh.geometry.toNonIndexed() : mesh.geometry.clone();
  const pos = geom.getAttribute('position');
  const target = new Float32Array(pos.count * 2);
  const corners = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()];
  const ab = new THREE.Vector3(), ac = new THREE.Vector3();
  for (let tri = 0; tri < pos.count; tri += 3) {
    for (let j = 0; j < 3; j++) {
      const v = corners[j].fromBufferAttribute(pos, tri + j).applyMatrix4(mesh.matrixWorld);
      v.set(v.x, -v.z, v.y);
    }
    const n = ab.subVectors(corners[1], corners[0]).cross(ac.subVectors(corners[2], corners[0]));
    let axis = 0;
    if (Math.abs(n.y) > Math.abs(n.x)) axis = 1;
    if (Math.abs(n.z) > Math.abs(n.getComponent(axis))) axis = 2;
    const chart = entry.charts[axis * 2 + Number(n.getComponent(axis) < 0)];
    if (!chart) continue;
    const [u0, v0, u1, v1, x, y, w, h] = chart;
    const [u, v] = axes[axis];
    for (let j = 0; j < 3; j++) {
      const offset = (tri + j) * 2;
      target[offset] = (x + w * ((corners[j].getComponent(u) - u0) / Math.max(u1 - u0, 1e-8))) / layout.size;
      target[offset + 1] = (y + h * ((corners[j].getComponent(v) - v0) / Math.max(v1 - v0, 1e-8))) / layout.size;
    }
  }
  geom.setAttribute('uv' + layout.uvChannel, new THREE.BufferAttribute(target, 2));
  return geom;
}

function withIndirect(THREE, material, atlas) {
  const copy = material.clone();
  copy.lightMap = atlas;
  copy.lightMapIntensity = Math.PI * layout.colorScale;
  const callback = material.onBeforeCompile;
  const oldKey = material.customProgramCacheKey();
  const chunk = THREE.ShaderChunk.lights_fragment_maps;
  const envDiffuse = 'iblIrradiance += getIBLIrradiance( geometryNormal );';
  if (!chunk.includes(envDiffuse)) throw new Error('Three.js room indirect shader contract changed');
  const bakedChunk = chunk.replace(envDiffuse, '/* static diffuse IBL is provided by the indirect atlas */');
  copy.onBeforeCompile = function (shader, renderer) {
    callback.call(this, shader, renderer);
    shader.fragmentShader = shader.fragmentShader.replace('#include <lights_fragment_maps>', bakedChunk);
  };
  copy.customProgramCacheKey = () => oldKey + '|R08-indirect-r187';
  copy.needsUpdate = true;
  return copy;
}

export function bindDiffuseAtlas(THREE, root, atlas) {
  root.updateWorldMatrix(true, true);
  const materialCache = new Map(), found = new Set();
  let count = 0;
  root.traverse(mesh => {
    if (!mesh.isMesh) return;
    const instance = staticInstance(mesh);
    const entry = byName.get(instance + '/' + normalizedName(mesh.name));
    if (!entry) return;
    found.add(entry.name);
    if (!mesh.userData.r08BakedIndirect) {
      mesh.geometry = writeChannel(THREE, mesh, entry);
      function bind(material) {
        if (!materialCache.has(material)) materialCache.set(material, withIndirect(THREE, material, atlas));
        return materialCache.get(material);
      }
      mesh.material = Array.isArray(mesh.material) ? mesh.material.map(bind) : bind(mesh.material);
      mesh.userData.r08BakedIndirect = true;
    }
    count++;
  });
  return {count, expected:layout.objects.length, missing:layout.objects.filter(e => !found.has(e.name)).map(e => e.name), channel:layout.uvChannel, scale:layout.colorScale};
}
