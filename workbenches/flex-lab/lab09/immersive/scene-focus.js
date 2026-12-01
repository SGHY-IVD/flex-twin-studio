import {
  Box3, BufferGeometry, Float32BufferAttribute, LineBasicMaterial, LineSegments,
  Raycaster, Vector2, Vector3
} from 'three';
import { sceneBounds } from './rendering.js';

function cornerFrame() {
  const points = [];
  for (const x of [-0.5, 0.5]) for (const y of [-0.5, 0.5]) for (const z of [-0.5, 0.5]) {
    for (const end of [[x * 0.76, y, z], [x, y * 0.76, z], [x, y, z * 0.76]]) {
      points.push(x, y, z, ...end);
    }
  }
  const geometry = new BufferGeometry();
  geometry.setAttribute('position', new Float32BufferAttribute(points, 3));
  const frame = new LineSegments(geometry, new LineBasicMaterial({
    color: 0xb3d9cc, transparent: true, opacity: 0.91,
    depthWrite: false, toneMapped: false
  }));
  frame.visible = false;
  frame.renderOrder = 500;
  return frame;
}

export function sceneFocus({ world, camera, root, resolveTarget, onSelect, onUse, titleFor, actionFor }) {
  const frame = cornerFrame();
  world.add(frame);
  const center = new Vector2(), ray = new Raycaster(), box = new Box3(), entryPoint = new Vector3();
  const eye = new Vector3(), size = new Vector3(), candidates = [], hits = [];
  const hint = document.querySelector('#hintPoint'), touchAction = document.querySelector('#touchAction');
  const target = document.querySelector('#target');
  let aimed = null, selected = null;

  function scan() {
    camera.updateWorldMatrix(true, false);
    root.updateWorldMatrix(true, true);
    ray.setFromCamera(center, camera);
    ray.far = 3.5;
    eye.copy(ray.ray.origin);
    candidates.length = 0;
    root.traverseVisible(mesh => {
      if (!mesh.isMesh || !mesh.layers.test(ray.layers)) return;
      const geometry = mesh.isInstancedMesh ? mesh : mesh.geometry;
      if (!geometry.boundingBox) geometry.computeBoundingBox();
      box.copy(geometry.boundingBox).applyMatrix4(mesh.matrixWorld);
      if (!ray.ray.intersectBox(box, entryPoint)) return;
      const near = box.containsPoint(eye) ? 0 : eye.distanceTo(entryPoint);
      if (near <= ray.far) candidates.push({ mesh, near });
    });
    candidates.sort((a, b) => a.near - b.near);
    let nearest = ray.far, result = null;
    for (const { mesh, near } of candidates) {
      if (near > nearest) break;
      hits.length = 0;
      mesh.raycast(ray, hits);
      for (const hit of hits) {
        if (hit.distance >= nearest) continue;
        const material = Array.isArray(mesh.material) ? mesh.material[hit.face?.materialIndex || 0] : mesh.material;
        const item = resolveTarget(mesh);
        // Glass on a registered consumable or hinged door is a selectable surface.
        // Unregistered architectural glass and fixed enclosure windows are look-through surfaces.
        if (!item?.entry && !item?.rig && material?.transmission > 0.65) continue;
        nearest = hit.distance;
        result = item;
      }
    }
    return result;
  }
  function paint() {
    const focus = aimed || selected;
    frame.visible = Boolean(focus);
    if (focus) {
      const bounds = sceneBounds(focus.object);
      if (!bounds.isEmpty()) {
        bounds.getCenter(frame.position);
        bounds.getSize(size);
        frame.scale.set(Math.max(0.01, size.x + 0.006), Math.max(0.01, size.y + 0.006), Math.max(0.01, size.z + 0.006));
        frame.material.color.setHex(focus.object === selected?.object ? 0x54e6b0 : 0xccdcd7);
      } else frame.visible = false;
    }
    target.classList.toggle('over-part', Boolean(aimed));
    const action = aimed ? actionFor(aimed) : '';
    const name = aimed ? titleFor(aimed) : '';
    const isTouch = document.body.classList.contains('touch-walk');
    const selectedHere = aimed && selected?.object === aimed.object;
    const text = name && [name, selectedHere ? '已选中' : '', action && !isTouch ? 'E ' + action : ''].filter(Boolean).join(' · ');
    if (hint.textContent !== text) hint.textContent = text;
    hint.hidden = !text;
    touchAction.hidden = !isTouch || !action;
    touchAction.textContent = action;
  }
  function refresh() { aimed = scan(); paint(); }
  function choose() {
    aimed = scan();
    selected = aimed;
    onSelect(selected);
    paint();
  }
  function use() {
    aimed = scan();
    if (aimed && actionFor(aimed)) {
      selected = aimed;
      onSelect(aimed);
      onUse(aimed);
    }
    paint();
  }
  touchAction.onclick = use;
  return {
    refresh, choose, use,
    clear() { aimed = selected = null; paint(); },
    inspect() {
      return { target: aimed?.assetId || null, targetTitle: aimed?.title || null,
        selected: selected?.assetId || null, frame: frame.visible };
    }
  };
}
