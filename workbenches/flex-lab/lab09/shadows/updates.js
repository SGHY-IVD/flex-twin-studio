// The room window sees the room door. The short-range instrument rail only sees
// the Flex deck. Keep their depth textures independently current.
export function shadowUpdates(renderer, rig) {
  const lights = [];
  rig.lights.traverse(light => {
    if (light.castShadow && light.shadow) {
      light.shadow.autoUpdate = false;
      light.shadow.needsUpdate = true;
      lights.push(light);
    }
  });
  let previousRail;
  const rail = lights.find(light => light.isSpotLight);
  function invalidate(scope = 'all') {
    renderer.shadowMap.needsUpdate = true;
    for (const light of lights) {
      if (light === rail && (scope === 'room-door' || !light.visible || light.intensity <= 0)) continue;
      light.shadow.needsUpdate = true;
    }
  }
  function prepareFrame() {
    // An independently switched/reparented fixture must render its first live map.
    const railState = rail && (rail.visible && rail.intensity > 0);
    const switched = previousRail !== railState;
    if (rail && (!railState || switched)) rail.shadow.needsUpdate = railState;
    previousRail = railState;
    if (lights.some(light => light.visible && light.shadow.needsUpdate)) {
      renderer.shadowMap.needsUpdate = true;
    } else if (switched && !railState) {
      renderer.shadowMap.needsUpdate = false;
    } else if (renderer.shadowMap.needsUpdate) {
      // Support other workbench callers (review camera tools, fixtures) requesting
      // a full refresh directly through Three's renderer-level flag.
      invalidate();
    }
  }
  return { invalidate, prepareFrame };
}
