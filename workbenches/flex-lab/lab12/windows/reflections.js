// Optics for the two broad faces of a clear PC sheet. Only the entering face
// draws. The normal PBR lighting evaluation supplies both room and lamp radiance.
const configured = new WeakSet();

export function applyPaneReflections(material) {
  if (material.userData.paneSurface !== 'face' || configured.has(material)) return material;
  configured.add(material);
  const compile = material.onBeforeCompile.bind(material);
  const previousKey = material.customProgramCacheKey();
  material.onBeforeCompile = function(shader, renderer) {
    compile(shader, renderer);
    shader.fragmentShader = shader.fragmentShader.replace('#include <lights_physical_fragment>', `
      #include <lights_physical_fragment>
      material.specularColor = vec3(0.05);
      material.specularColorBlended = material.specularColor;
    `).replace('#include <opaque_fragment>', `
      float cosView = saturate(dot(normal, geometryViewDir));
      float frontReflection = 0.05 + 0.95 * pow(1.0 - cosView, 5.0);
      // Sum the internal bounces between two parallel air/PC interfaces.
      float sheetGain = 2.0 / (1.0 + frontReflection);
      float sheetReflection = frontReflection * sheetGain;
      float tintCoverage = opacity * 0.30 * (1.0 - sheetReflection);
      diffuseColor.a = sheetReflection + tintCoverage;
      // With straight-alpha blending the shader must supply the colour of
      // the covered fraction. Otherwise the blend attenuates specular twice.
      outgoingLight = (totalSpecular * sheetGain + totalDiffuse * tintCoverage) / diffuseColor.a;
      #include <opaque_fragment>
    `);
  };
  material.customProgramCacheKey = () => previousKey + '-flex-pc-sheet-v1';
  return material;
}
