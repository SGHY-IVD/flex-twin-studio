import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import validator from 'gltf-validator';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { analyzeClip, inversePairs, nodeObjects, scopes, subtree } from './motion.mjs';

const args = process.argv.slice(2);
if (args.length < 2) {
  console.error('node audit.mjs <models-directory> <report.json> [asset-id ...]');
  process.exit(2);
}
const [directory, output, ...filter] = args,
  models = path.resolve(directory);
const results = [],
  errors = [];
globalThis.self = globalThis;
// Khronos validates original image containers. Pose evaluation only needs glTF geometry/TRS.
globalThis.createImageBitmap = async () => ({ width: 1, height: 1, close() {} });
function pathsAt(folder) {
  return fs
    .readdirSync(folder, { withFileTypes: true })
    .flatMap((e) => {
      const p = path.join(folder, e.name);
      return e.isDirectory() ? pathsAt(p) : e.name.endsWith('.glb') ? [p] : [];
    })
    .sort();
}
function glbDoc(bytes) {
  if (
    bytes.toString('ascii', 0, 4) !== 'glTF' ||
    bytes.readUInt32LE(4) !== 2 ||
    bytes.readUInt32LE(8) !== bytes.length
  )
    throw Error('invalid GLB header');
  const n = bytes.readUInt32LE(12);
  if (bytes.toString('ascii', 16, 20) !== 'JSON' || 20 + n > bytes.length)
    throw Error('invalid GLB JSON chunk');
  return JSON.parse(bytes.toString('utf8', 20, 20 + n));
}
function checkContract(asset, doc, scope, clipByName) {
  const { data } = scope,
    fail = (msg) => errors.push({ asset, owner: scope.owner, error: msg });
  if (
    data.schemaVersion !== 1 ||
    !data.initialState ||
    Array.isArray(data.initialState) ||
    !Array.isArray(data.actions) ||
    !Array.isArray(data.mechanisms)
  ) {
    fail('incomplete motion schema');
    return [];
  }
  const tree = subtree(doc, scope.roots),
    names = new Map();
  for (const i of tree) {
    const n = doc.nodes[i].name;
    if (n) {
      if (!names.has(n)) names.set(n, []);
      names.get(n).push(i);
    }
  }
  const stateKeys = Object.keys(data.initialState),
    seen = new Set(),
    actions = [];
  for (const a of data.actions) {
    if (
      !a.id ||
      seen.has(a.id) ||
      !a.label ||
      !a.kind ||
      !Array.isArray(a.targets) ||
      typeof a.holdLast !== 'boolean' ||
      !a.requires ||
      !a.sets ||
      a.playback !== 'once'
    ) {
      fail('invalid/duplicate action ' + a.id);
      continue;
    }
    seen.add(a.id);
    const keySets = [...Object.keys(a.requires), ...Object.keys(a.sets)];
    if (keySets.some((k) => !stateKeys.includes(k))) fail('undeclared state key: ' + a.id);
    const missing = a.targets.filter((n) => (names.get(n) || []).length !== 1);
    if (missing.length) fail('unresolved/ambiguous targets for ' + a.id + ': ' + missing.join(', '));
    if (!a.clip) {
      if (a.stateOnly === true) {
        for (const [name, visible] of Object.entries(a.visibility || {})) {
          if ((names.get(name) || []).length !== 1 || typeof visible !== 'boolean')
            fail('invalid visibility target: ' + a.id);
        }
      } else if (a.transfer) {
        const tr = a.transfer;
        if (
          !tr.actor ||
          !tr.assetId ||
          !tr.sourceAnchor ||
          !tr.destinationAnchor ||
          tr.sourceAnchor === tr.destinationAnchor
        )
          fail('incomplete transfer: ' + a.id);
        if (!names.has(tr.sourceAnchor) || !names.has(tr.destinationAnchor))
          fail('missing endpoint anchor: ' + a.id);
        for (const id of tr.assetIds || [tr.assetId]) {
          const roots = [models, process.env.FLEX_QA_DEPENDENCY_MODELS].filter(Boolean);
          const file = roots.map((d) => path.join(d, id + '.glb')).find((p) => fs.existsSync(p));
          if (!file) {
            fail('missing transfer payload ' + id);
            continue;
          }
          const payload = glbDoc(fs.readFileSync(file)),
            nodes = new Set(payload.nodes.map((n) => n.name));
          for (const key of ['payloadAnchor', 'pickupAnchor', 'dropAnchor']) {
            if (tr[key] && !nodes.has(tr[key])) fail('missing payload ' + key + ': ' + id + '/' + tr[key]);
          }
        }
      } else {
        fail('an action requires a clip, stateOnly or transfer: ' + a.id);
        continue;
      }
      actions.push({
        id: a.id,
        kind: a.kind,
        backend: a.transfer ? 'external-transfer' : a.visibility ? 'visibility' : 'state-only',
        requires: a.requires,
        sets: a.sets,
        targets: a.targets,
      });
      continue;
    }
    const clip = clipByName.get(a.clip);
    if (!clip) {
      fail('missing or ambiguous clip ' + a.clip);
      continue;
    }

    if (!clip.targetNodes.every((i) => tree.has(i))) fail('clip escapes instance subtree: ' + a.clip);
    const targetIds = a.targets.filter((n) => names.get(n)?.length === 1).map((n) => names.get(n)[0]);
    const driven = new Set(clip.targetNodes);
    const descendants = subtree(doc, clip.targetNodes);
    if (targetIds.some((i) => !descendants.has(i) && ![...subtree(doc, [i])].some((j) => driven.has(j))))
      fail('declared target has no animated relation: ' + a.id);
    if (clip.observedShape === 'stationary')
      fail('action has no measurable movement at authored keys: ' + a.id);
    if (!clip.affectedMeshes) fail('no renderable descendant of animated nodes: ' + a.id);
    actions.push({
      id: a.id,
      clip: a.clip,
      kind: a.kind,
      backend: 'native-glTF',
      holdLast: a.holdLast,
      requires: a.requires,
      sets: a.sets,
      targets: a.targets,
      observedShape: clip.observedShape,
    });
  }
  // Enumerate actual reachable combinations rather than accepting keys in isolation.
  const todo = [data.initialState],
    visited = new Set(),
    reachable = new Set();
  const key = (s) =>
    JSON.stringify(
      stateKeys
        .slice()
        .sort()
        .map((k) => [k, s[k]]),
    );
  for (let i = 0; i < todo.length; i++) {
    const state = todo[i],
      current = key(state);
    if (visited.has(current)) continue;
    visited.add(current);
    for (const a of actions)
      if (Object.entries(a.requires).every(([k, v]) => state[k] === v)) {
        reachable.add(a.id);
        const next = { ...state, ...a.sets };
        if (!visited.has(key(next))) todo.push(next);
      }
  }
  for (const a of actions) if (!reachable.has(a.id)) fail('action unreachable from initial state: ' + a.id);
  return actions;
}

const files = pathsAt(models)
  .map((file) => ({ file, asset: path.relative(models, file).split(path.sep).join('/').slice(0, -4) }))
  .filter(({ asset }) => !filter.length || filter.includes(asset));
if (!files.length) throw Error('No selected GLBs found');
for (const id of filter) if (!files.some((item) => item.asset === id)) throw Error('Unknown asset ' + id);
for (const { file, asset } of files) {
  try {
    const raw = fs.readFileSync(file),
      doc = glbDoc(raw);
    const item = {
      asset,
      sha256: crypto.createHash('sha256').update(raw).digest('hex'),
      bytes: raw.length,
      images: doc.images?.length || 0,
      materials: doc.materials?.length || 0,
      clips: [],
      contracts: [],
    };
    const embedded = (entry) => !entry.uri || entry.uri.startsWith('data:');
    if (![...(doc.buffers || []), ...(doc.images || [])].every(embedded))
      throw Error('contains an external buffer or image dependency');
    const report = await validator.validateBytes(new Uint8Array(raw), {
      maxIssues: 0,
      uri: path.basename(file),
    });
    item.validator = {
      errors: report.issues.numErrors,
      warnings: report.issues.numWarnings,
      warningsByCode: report.issues.messages
        .filter((m) => m.severity === 1)
        .reduce((counts, m) => {
          counts[m.code] = (counts[m.code] || 0) + 1;
          return counts;
        }, {}),
      unsupported: [
        ...new Set(
          report.issues.messages.filter((m) => m.code === 'UNSUPPORTED_EXTENSION').map((m) => m.message),
        ),
      ],
    };
    if (report.issues.numErrors)
      errors.push({
        asset,
        error: 'Khronos validation',
        messages: report.issues.messages.filter((m) => m.severity === 0),
      });
    if (doc.animations?.length) {
      const gltf = await new GLTFLoader().parseAsync(
        raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength),
        '',
      );
      const objects = nodeObjects(gltf);
      item.clips = doc.animations.map((_, i) => analyzeClip(gltf, i, objects));
    }
    const clipByName = new Map();
    for (const c of item.clips) clipByName.set(c.name, clipByName.has(c.name) ? null : c);
    for (const s of scopes(doc)) {
      const actions = checkContract(asset, doc, s, clipByName);
      const pairs = inversePairs(actions, clipByName);
      for (const pair of pairs) {
        if (pair.maxEndpointDelta > 1e-5)
          errors.push({
            asset,
            owner: s.owner,
            error: 'inverse clips have discontinuous shared endpoints',
            pair,
          });
      }
      item.contracts.push({
        owner: s.owner,
        initialState: s.data.initialState,
        actions,
        inversePairs: pairs,
        mechanisms: s.data.mechanisms,
      });
    }
    item.lampBindings = (doc.materials || [])
      .filter((m) => m.extras?.flexVisualLamp)
      .map((m) => ({ material: m.name, ...m.extras.flexVisualLamp }));

    results.push(item);
  } catch (err) {
    errors.push({ asset, error: err.message });
  }
  if (results.length && results.length % 25 === 0) console.log(results.length + ' assets inspected');
}
const summary = {
  inputFiles: files.length,
  completed: results.length,
  validator: validator.version(),
  errors: errors.length,
  reciprocalClipPairs: results.reduce(
    (n, r) => n + r.contracts.reduce((a, c) => a + c.inversePairs.length, 0),
    0,
  ),
  lampBindings: results.reduce((n, r) => n + r.lampBindings.length, 0),
  embeddedImages: results.reduce((n, r) => n + r.images, 0),
  clips: results.reduce((n, r) => n + r.clips.length, 0),
  contractActions: results.reduce((n, r) => n + r.contracts.reduce((a, c) => a + c.actions.length, 0), 0),
};
fs.mkdirSync(path.dirname(output), { recursive: true });
fs.writeFileSync(output, JSON.stringify({ summary, errors, assets: results }, null, 2) + '\n');
console.log(JSON.stringify(summary));
if (errors.length) process.exitCode = 1;
