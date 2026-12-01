import footprint from './baked/contact.json';

// Separate from the static room atlas so the near-field visibility follows the assembled machine.
export async function bindBenchContact(THREE, room, url) {
  const bench = room.getObjectByName(footprint.receiver);
  const host = room.getObjectByName(footprint.root);
  if (!bench?.userData.r08BakedIndirect || !host || !bench.isMesh) {
    throw new Error('Instrument contact requires the installed machine and baked worktop');
  }
  const texture = await new THREE.TextureLoader().loadAsync(url);
  texture.name = 'Flex lower chassis • local contact visibility';
  texture.colorSpace = THREE.NoColorSpace;
  texture.flipY = true;
  texture.wrapS = texture.wrapT = THREE.ClampToEdgeWrapping;
  const inverse = new THREE.Matrix4();
  const bounds = new THREE.Vector4(...footprint.xzBounds);
  function update() {
    host.updateWorldMatrix(true, false);
    inverse.copy(host.matrixWorld).invert();
  }
  update();
  const shaderDeclaration = `
    varying vec3 flexBenchLocal;
    uniform sampler2D flexBenchVisibility;
    uniform vec4 flexBenchBounds;
    uniform float flexBenchBaseHeight;
    uniform float flexBenchRange;
    float flexBenchContact( vec3 viewNormal ) {
      vec2 uv = (flexBenchLocal.xz-flexBenchBounds.xy) / (flexBenchBounds.zw-flexBenchBounds.xy);
      vec2 inside = step(vec2(0.), uv) * step(uv, vec2(1.));
      float heightWeight = 1.0 - smoothstep(0.001, flexBenchRange, abs(flexBenchBaseHeight-flexBenchLocal.y));
      float upward = smoothstep(.80, .99, transformNormalByInverseViewMatrix(viewNormal, viewMatrix).y);
      float visibility = texture2D(flexBenchVisibility, uv).r;
      return mix(1.,visibility,upward*heightWeight*inside.x*inside.y);
    }
  `;
  function patch(source) {
    const material = source.clone();
    const compileSource = source.onBeforeCompile;
    const sourceKey = source.customProgramCacheKey();
    material.onBeforeCompile = function(shader, renderer) {
      compileSource.call(this, shader, renderer);
      shader.uniforms.flexBenchInverse = {value:inverse};
      shader.uniforms.flexBenchVisibility = {value:texture};
      shader.uniforms.flexBenchBounds = {value:bounds};
      shader.uniforms.flexBenchBaseHeight = {value:footprint.baseY};
      shader.uniforms.flexBenchRange = {value:footprint.radius};
      shader.vertexShader = 'varying vec3 flexBenchLocal;\nuniform mat4 flexBenchInverse;\n' + shader.vertexShader.replace(
        '#include <project_vertex>',
        '#include <project_vertex>\nflexBenchLocal = (flexBenchInverse * modelMatrix * vec4(transformed,1.0)).xyz;'
      );
      // This chunk has already been expanded by the room lightmap callback.
      const original = 'irradiance += lightMapIrradiance;';
      if (!shader.fragmentShader.includes(original)) throw new Error('Missing bench indirect irradiance');
      shader.fragmentShader = shader.fragmentShader.replace('#include <common>', '#include <common>\n'+shaderDeclaration)
        .replace(original, 'irradiance += lightMapIrradiance * flexBenchContact(geometryNormal);');
    };
    material.customProgramCacheKey = () => sourceKey + '|flex-contact-visibility';
    material.needsUpdate = true;
    return material;
  }
  bench.material = Array.isArray(bench.material) ? bench.material.map(patch) : patch(bench.material);
  const oldBeforeRender = bench.onBeforeRender;
  bench.onBeforeRender = function(...args) {
    oldBeforeRender.apply(this, args);
    update();
  };
  bench.userData.r08ContactVisibility = true;
  return {bound:true, update};
}
