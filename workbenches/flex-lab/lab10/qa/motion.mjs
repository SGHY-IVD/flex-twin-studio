import { AnimationMixer, Box3, LoopOnce, Vector3 } from 'three';

// Use actual glTF node indices. Three.js sanitizes duplicate names on import.
export function nodeObjects(gltf) {
  const nodes = new Map();
  gltf.scene.traverse((object) => {
    const index = gltf.parser.associations.get(object)?.nodes;
    if (Number.isInteger(index)) nodes.set(index, object);
  });
  return nodes;
}

export function scopes(doc) {
  const scene = doc.scenes[doc.scene ?? 0];
  const result = [];
  if (scene.extras?.fdt_module_motion) {
    result.push({ owner: 'scene', roots: scene.nodes, data: scene.extras.fdt_module_motion });
  }
  for (const [i, node] of doc.nodes.entries()) {
    if (node.extras?.fdt_module_motion) {
      result.push({ owner: i, roots: [i], data: node.extras.fdt_module_motion });
    }
  }
  return result;
}

export function subtree(doc, roots) {
  const result = new Set(),
    stack = roots.slice();
  while (stack.length) {
    const i = stack.pop();
    if (result.has(i)) continue;
    result.add(i);
    stack.push(...(doc.nodes[i].children || []));
  }
  return result;
}

export function clampedPlayer(root, clip) {
  const mixer = new AnimationMixer(root);
  const action = mixer.clipAction(clip);
  action.setLoop(LoopOnce, 1);
  action.clampWhenFinished = true;
  return {
    at(phase) {
      // A cyclic track at phase 1 must expose its authored final key, not wrap to key 0.
      action.reset().play();
      mixer.setTime(phase * clip.duration);
      root.updateMatrixWorld(true);
    },
    dispose() {
      action.stop();
      mixer.uncacheRoot(root);
      root.updateMatrixWorld(true);
    },
  };
}

export function phaseSamples(clip) {
  const keys = [...new Set(clip.tracks.flatMap((t) => Array.from(t.times)))].sort((a, b) => a - b);
  const phases = new Set([0, 0.125, 0.25, 0.375, 0.5, 0.625, 0.75, 0.875, 1]);
  // Include all authored times, so repeated or fast cycles cannot alias to rest.
  for (const k of keys) phases.add(k / clip.duration);
  return [...phases].sort((a, b) => a - b);
}

function matrixDifference(a, b) {
  return a.reduce((maximum, x, i) => Math.max(maximum, Math.abs(x - b[i])), 0);
}

function meshCandidates(objects) {
  const meshes = new Set();
  for (const object of objects) {
    object.traverse((o) => {
      if (o.isMesh && [].concat(o.material).some((m) => m?.visible && m.opacity > 0)) meshes.add(o);
    });
  }
  return [...meshes];
}

export function analyzeClip(gltf, index, objects) {
  const raw = gltf.parser.json.animations[index],
    clip = gltf.animations[index];
  if (!Number.isFinite(clip.duration) || !(clip.duration > 0))
    throw Error('zero or invalid clip duration: ' + clip.name);
  const indices = [...new Set(raw.channels.map((c) => c.target.node))];
  const targets = indices.map((i) => objects.get(i));
  if (targets.some((o) => !o)) throw Error('animated node outside the default scene: ' + clip.name);
  const meshes = meshCandidates(targets);
  const player = clampedPlayer(gltf.scene, clip);
  const phases = phaseSamples(clip),
    variants = [];
  const endpoints = [];
  let rest,
    peak = 0,
    finish = 0,
    peakPhase = 0;
  try {
    for (const phase of phases) {
      player.at(phase);
      const poses = targets.map((o) => [...o.matrixWorld.elements, ...(o.morphTargetInfluences || [])]);
      if (!rest) rest = poses;
      const delta = Math.max(...poses.map((pose, i) => matrixDifference(pose, rest[i])));
      if (!Number.isFinite(delta)) throw Error('non-finite evaluated pose in ' + clip.name);
      if (delta > peak) {
        peak = delta;
        peakPhase = phase;
      }
      if (phase === 1) finish = delta;
      if (phase === 0 || phase === 1) {
        const pose = new Map();
        pose.collapsed = new Set();
        for (const { target } of raw.channels) {
          const o = objects.get(target.node);
          const e = o.matrixWorld.elements;
          if (Math.max(...[0, 1, 2, 4, 5, 6, 8, 9, 10].map((i) => Math.abs(e[i]))) < 1e-7)
            pose.collapsed.add(target.node);
          const properties = { translation: o.position, rotation: o.quaternion, scale: o.scale };
          const value = properties[target.path]?.toArray() || [...(o.morphTargetInfluences || [])];
          pose.set(target.node + '/' + target.path, value);
        }
        endpoints.push(pose);
      }
      if ([0, 0.25, 0.5, 0.75, 1].includes(phase)) {
        let nonCollapsed = 0;
        const affectedBounds = new Box3();
        for (const m of meshes) {
          if (!m.geometry.boundingBox) m.geometry.computeBoundingBox();
          const box = m.geometry.boundingBox.clone().applyMatrix4(m.matrixWorld);
          const extent = box
            .getSize(new Vector3())
            .toArray()
            .sort((a, b) => b - a);
          let visible = true;
          for (let p = m; p; p = p.parent)
            if (!p.visible) {
              visible = false;
              break;
            }
          if (visible && extent[1] > 1e-7) {
            nonCollapsed++;
            affectedBounds.union(box);
          }
        }
        variants.push({
          phase,
          delta,
          nonCollapsedAffectedMeshes: nonCollapsed,
          boundsMetres: affectedBounds.isEmpty()
            ? null
            : [affectedBounds.min.toArray(), affectedBounds.max.toArray()],
        });
      }
    }
  } finally {
    player.dispose();
  }
  const shape =
    peak < 1e-7
      ? 'stationary'
      : finish < Math.max(1e-7, peak * 1e-5)
        ? 'returns-to-start'
        : 'different-endpoints';
  const result = {
    name: clip.name,
    durationSeconds: clip.duration,
    channels: raw.channels.length,
    targetNodes: indices,
    targetNames: indices.map((i) => gltf.parser.json.nodes[i].name),
    samples: phases.length,
    peakPhase,
    peakMatrixOrMorphDelta: peak,
    endMatrixOrMorphDelta: finish,
    observedShape: shape,
    affectedMeshes: meshes.length,
    poses: variants,
  };
  // Preserve native endpoint values in memory while keeping large scene reports compact.
  Object.defineProperty(result, 'endpoints', { value: endpoints });
  return result;
}

function componentDistance(channel, a, b) {
  const delta = matrixDifference(a, b);
  // Unit quaternion q and -q represent the same orientation.
  return channel.endsWith('/rotation')
    ? Math.min(
        delta,
        matrixDifference(
          a,
          b.map((x) => -x),
        ),
      )
    : delta;
}

export function inversePairs(actions, clips) {
  const pairs = [];
  const retained = actions.filter((action) => action.clip && action.holdLast);
  for (const [i, a] of retained.entries()) {
    for (const b of retained.slice(i + 1)) {
      const keys = Object.keys(a.sets);
      if (!keys.length || keys.length !== Object.keys(b.sets).length) continue;
      if (
        !keys.every(
          (k) => a.sets[k] === b.requires[k] && b.sets[k] === a.requires[k] && a.requires[k] !== a.sets[k],
        )
      )
        continue;
      const [a0, a1] = clips.get(a.clip).endpoints;
      const [b0, b1] = clips.get(b.clip).endpoints;
      const shared = [...a0.keys()].filter((key) => b0.has(key));
      let maxEndpointDelta = 0,
        collapsedChannelTransitions = 0;
      for (const key of shared) {
        const index = Number(key.split('/')[0]);
        for (const [from, to] of [
          [a1, b0],
          [b1, a0],
        ]) {
          // Hidden tips may be reset to staging positions between pickups. A
          // translation/rotation jump has no visible effect while both scales are zero.
          if (!key.endsWith('/scale') && from.collapsed.has(index) && to.collapsed.has(index)) {
            collapsedChannelTransitions++;
            continue;
          }
          maxEndpointDelta = Math.max(maxEndpointDelta, componentDistance(key, from.get(key), to.get(key)));
        }
      }
      pairs.push({
        actions: [a.id, b.id],
        sharedChannels: shared.length,
        collapsedChannelTransitions,
        maxEndpointDelta,
      });
    }
  }
  return pairs;
}
