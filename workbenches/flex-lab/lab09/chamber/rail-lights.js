// RectAreaLight is a viewer capability. The emitting faces and their location
// travel in the GLB; this adapter attaches the existing rig to those faces.
import {Matrix4, Vector3} from 'three';

export function installRailLights(host, rig, renderer, redraw, notify) {
  const faces = new Map();
  host.traverse(object => {
    if (!object.isMesh) return;
    for (const material of [].concat(object.material)) {
      if (material.userData.material_key === 'flex_chamber_led_diffuser') {
        faces.set(material.userData.railSide, {object, material});
      }
    }
  });
  if (!faces.has('left') || !faces.has('right')) return;
  const spot = rig.lights.children.find(light => light.isSpotLight);
  const spotIntensity = spot?.intensity;
  const pairs = ['left', 'right'].map((side, index) => {
    const {object, material} = faces.get(side);
    const data = material.userData;
    const outward = new Vector3(...data.railNormal).normalize();
    const back = outward.clone().negate(), along = new Vector3(0,0,1);
    const across = along.clone().cross(back).normalize();
    const lamp = rig.leds[index];
    const flux = lamp.width * lamp.height * lamp.intensity;
    // Reparent each existing fixture exactly once. The aperture normal points
    // into the enclosure, matching the sloping extrusion on both side walls.
    object.add(lamp);
    lamp.width = data.railWidth;
    lamp.height = data.railLength;
    lamp.intensity = flux / (lamp.width * lamp.height);
    lamp.position.fromArray(data.railCenter).addScaledVector(outward, .0005);
    lamp.quaternion.setFromRotationMatrix(new Matrix4().makeBasis(across, along, back));
    if (side === 'left' && spot) {
      object.add(spot);
      spot.position.copy(lamp.position);
    }
    return {lamp, material, intensity:lamp.intensity, emission:data.railEmission};
  });
  let enabled = true;
  function set(next) {
    enabled = !!next;
    for (const {lamp, material, intensity, emission} of pairs) {
      lamp.intensity = enabled ? intensity : 0;
      material.emissiveIntensity = enabled ? emission : 0;
    }
    if (spot) {spot.intensity = enabled ? spotIntensity : 0; spot.shadow.needsUpdate = true;}
    renderer.shadowMap.needsUpdate = true;
    redraw();
    return enabled;
  }
  const toggle = () => set(!enabled);
  window.addEventListener('keydown', e => {
    if (e.code !== 'KeyL' || e.repeat || e.altKey || e.ctrlKey || e.metaKey ||
        e.isComposing || e.target.closest?.('input, textarea, select, [contenteditable=true]')) return;
    e.preventDefault();
    notify(toggle() ? '机腔照明已开启' : '机腔照明已关闭');
  });
  window.flexChamberLights = {set, toggle, state:()=>enabled};
}
