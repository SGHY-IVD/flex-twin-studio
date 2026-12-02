// The capture positions and projection boxes use the same metre-scale world space as the assembled lab.
import {ShaderChunk, Vector3} from 'three';

const rawLookup = 'envMapRotation * reflectVec, roughnessToMip( roughness )';
if (!ShaderChunk.envmap_physical_pars_fragment.includes(rawLookup)) {
  throw new Error('Unexpected physical environment shader for the pinned Three.js version');
}
const lookup = ShaderChunk.envmap_physical_pars_fragment.replace(rawLookup,
  'envMapRotation * flexProbeDirection(reflectVec), roughnessToMip( roughness )');
const projection = `
varying vec3 flexWorldPosition;
uniform vec3 flexBoxMin;
uniform vec3 flexBoxMax;
uniform vec3 flexProbeOrigin;
vec3 flexProbeDirection(vec3 ray) {
  vec3 r = sign(ray + vec3(1e-12)) * max(abs(ray), vec3(1e-5));
  vec3 exitDistance = max((flexBoxMin - flexWorldPosition) / r, (flexBoxMax - flexWorldPosition) / r);
  float hit = min(min(exitDistance.x,exitDistance.y),exitDistance.z);
  if (hit <= 0.0) return ray;
  return normalize(flexWorldPosition + ray * hit - flexProbeOrigin);
}
`;
function withProbe(material, cube, settings, intensity, insideEnclosure) {
  const m = material.clone();
  m.envMap = cube;
  m.envMapIntensity = intensity;
  const previous = m.onBeforeCompile.bind(m);
  m.onBeforeCompile = function(shader, renderer) {
    previous(shader, renderer);
    for(const [key,value] of Object.entries({flexBoxMin:settings.box[0], flexBoxMax:settings.box[1], flexProbeOrigin:settings.origin})) {
      shader.uniforms[key]={value:new Vector3(...value)};
    }
    shader.vertexShader='varying vec3 flexWorldPosition;\n'+shader.vertexShader.replace('#include <project_vertex>',`
      #include <project_vertex>
      vec4 flexVertex = vec4(transformed,1.0);
      #ifdef USE_BATCHING
        flexVertex = batchingMatrix * flexVertex;
      #endif
      #ifdef USE_INSTANCING
        flexVertex = instanceMatrix * flexVertex;
      #endif
      flexWorldPosition = (modelMatrix * flexVertex).xyz;`);
    if(insideEnclosure) {
      // Resist unshadowed room luminaires shining through the instrument roof.
      // Small enclosure rail lights retain their full contribution.
      const area='rectAreaLight = rectAreaLights[ i ];';
      const chunk=ShaderChunk.lights_fragment_begin.replace(area,area+
        '\n        if (length(rectAreaLight.halfWidth) > 0.08) rectAreaLight.color *= 0.16;');
      shader.fragmentShader=shader.fragmentShader.replace('#include <lights_fragment_begin>',chunk);
    }
    shader.fragmentShader=projection+shader.fragmentShader.replace('#include <envmap_physical_pars_fragment>',lookup);
  };
  m.customProgramCacheKey=()=>insideEnclosure?'flex-bpcem-chamber-r187':'flex-bpcem-door-r187';
  return m;
}

export function bindInstrumentProbes(host, chamberCube, glassCube, probes){
  const checked = new WeakSet(), chamberMaterials = new WeakMap(), paneMaterials = new WeakMap(), center = new Vector3();
  function variant(material, interior) {
    if (!material.isMeshStandardMaterial || material.emissiveIntensity>1 || material.name==='UI') return material;
    const pane = material.userData.material_key==='flex_polycarbonate'||material.name.includes('FLEX_POLYCARBONATE');
    if (!pane && (!interior || material.transmission>.65)) return material;
    const cache=pane?paneMaterials:chamberMaterials;
    if(!cache.has(material))cache.set(material,withProbe(material,pane?glassCube:chamberCube,pane?probes.glass:probes.chamber,pane?.40:.33,!pane));
    return cache.get(material);
  }
  return () => {
    host.updateWorldMatrix(true,true);
    host.traverse(o=>{
      if(!o.isMesh || checked.has(o)) return;
      const g=o.isInstancedMesh?o:o.geometry;
      if(!g.boundingBox)g.computeBoundingBox();
      g.boundingBox.getCenter(center).applyMatrix4(o.matrixWorld);
      const [lo,hi]=probes.chamber.box;
      const inside = center.x>=lo[0]&&center.y>=lo[1]&&center.z>=lo[2]&&center.x<=hi[0]&&center.y<=hi[1]&&center.z<=hi[2];
      o.material=Array.isArray(o.material)?o.material.map(m=>variant(m,inside)):variant(o.material,inside);
      checked.add(o);
    });
  };
}
