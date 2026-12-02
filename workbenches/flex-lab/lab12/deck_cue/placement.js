import {BufferGeometry, Float32BufferAttribute, LineBasicMaterial, LineSegments, Vector3} from 'three';
import {sceneBounds} from './rendering.js';

// Keep the installation cue outside the assembly tree. It can never become
// an anchor, a raycast target or part of a saved configuration.
export function placementCue(world, rows, redraw) {
  let brackets, target, started = null, reduced = false;
  const size = new Vector3();
  function createBrackets() {
    const vertices = [];
    for (const x of [-.5, .5]) for (const y of [-.5, .5]) for (const z of [-.5, .5]) {
      vertices.push(x,y,z, x*.62,y,z, x,y,z, x,y*.62,z, x,y,z, x,y,z*.62);
    }
    const geometry = new BufferGeometry();
    geometry.setAttribute('position', new Float32BufferAttribute(vertices, 3));
    const material = new LineBasicMaterial({color:0x63f5d5, transparent:true, depthWrite:false, toneMapped:false});
    const lines = new LineSegments(geometry, material);
    lines.name = 'Deck installation feedback';
    lines.renderOrder = 501;
    world.add(lines);
    return lines;
  }
  window.addEventListener('flex:deck-installed', ({detail}) => {
    const entry = rows().find(row => row.id === detail?.id);
    if (!entry) return;
    brackets ??= createBrackets();
    target = entry.object;
    // Shader compilation and asset registration may delay the next draw.
    started = null;
    reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    redraw();
  });
  return function tick(t, visible) {
    if (!target) return;
    started ??= t;
    const elapsed = Math.max(0, t - started);
    if (!visible || !target.parent || !target.visible || elapsed >= 1100) {
      brackets.visible = false;
      target = null;
      return;
    }
    const box = sceneBounds(target);
    if (box.isEmpty()) { brackets.visible = false; target = null; return; }
    const settle = reduced ? 0 : (1 - Math.min(1, elapsed / 400)) ** 2;
    box.getCenter(brackets.position);
    // The frame contracts toward the real object, leaving its transform untouched.
    brackets.position.y += settle * .012;
    brackets.scale.copy(box.getSize(size)).addScalar(.004 + settle * .018);
    brackets.material.opacity = reduced ? .8 : Math.min(1,(1100-elapsed)/400) * .9;
    brackets.visible = true;
    if (reduced) {
      if (!brackets.userData.expiry) brackets.userData.expiry = setTimeout(() => {
        brackets.userData.expiry = null;
        redraw();
      }, Math.ceil(1100 - elapsed));
    } else redraw();
  };
}
