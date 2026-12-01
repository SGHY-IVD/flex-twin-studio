// Compare a rebuilt R09 catalogue with the checked-in R08 sources.
// Run with --help for installation and path options.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const {parseArgs} = require('node:util');

const {values: options} = parseArgs({options: {
  'baseline-root': {type:'string', default:path.resolve(__dirname, '../..')},
  'release-root': {type:'string', default:path.resolve(__dirname, '../out')},
  'report': {type:'string', default:path.join(__dirname, 'gltf-validation.json')},
  'validator-module': {type:'string'},
  help: {type:'boolean'}
}});
if (options.help) {
  console.log(`node validate-library.cjs [--baseline-root DIR] [--release-root DIR] [--report FILE] [--validator-module PATH]
The baseline and release directories must contain assets-r08.json or assets-r09.json and models/.
Install gltf-validator@2.0.0-dev.3.10 locally, or use npm install --prefix DIR gltf-validator@2.0.0-dev.3.10
and pass --validator-module DIR/node_modules/gltf-validator. Exit status is nonzero on errors or ABI changes.`);
  process.exit(0);
}

const severities = ['error','warning','info','hint'];
const version = '2.0.0-dev.3.10';
const validator = require(options['validator-module'] ? path.resolve(options['validator-module']) : 'gltf-validator');
const sha = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const readJson = p => JSON.parse(fs.readFileSync(p));
function canonical(value) {
  if (Array.isArray(value)) return value.map(canonical);
  if (value === null || typeof value !== 'object') return value;
  return Object.fromEntries(Object.keys(value).sort().map(k => [k, canonical(value[k])]));
}
const signature = value => sha(JSON.stringify(canonical(value)));
const coverage = () => Object.fromEntries(severities.map(n=>[n,{}]));
function countIssue(totals, message) {
  const group = totals[severities[message.severity]];
  group[message.code] = (group[message.code] || 0) + 1;
}
function modelFiles(dir) {
  const files = [];
  for (const entry of fs.readdirSync(dir,{withFileTypes:true})) {
    const p=path.join(dir,entry.name);
    if (entry.isDirectory()) files.push(...modelFiles(p));
    else if (entry.name.endsWith('.glb')) files.push(p);
  }
  return files;
}

// Compare the actual sampled animation/skin attributes, including interleaved
// accessors, so moving bytes elsewhere in the GLB does not change this digest.
function attribute(doc, bin, id) {
  const a = doc.accessors[id], view = doc.bufferViews[a.bufferView];
  if (a.sparse || !view) throw new Error('Unexpected sparse/implicit animation or skin accessor');
  const components = {SCALAR:1,VEC2:2,VEC3:3,VEC4:4,MAT4:16}[a.type];
  const bytesPerComponent = {5120:1,5121:1,5122:2,5123:2,5125:4,5126:4}[a.componentType];
  if (!components || !bytesPerComponent) throw new Error('Unsupported sampled accessor layout');
  const width = components*bytesPerComponent, stride = view.byteStride || width;
  const start = (view.byteOffset || 0) + (a.byteOffset || 0);
  const hash = crypto.createHash('sha256');
  for (let i=0; i<a.count; i++) hash.update(bin.subarray(start+i*stride,start+i*stride+width));
  return [a.type,a.componentType,a.normalized || false,a.count,hash.digest('hex')];
}
function structure(bytes) {
  const jsonSize = bytes.readUInt32LE(12);
  const doc = JSON.parse(bytes.toString('utf8',20,20+jsonSize)), bin = bytes.subarray(28+jsonSize);
  const nodes = doc.nodes || [];
  const anchors = nodes.filter(n=>/ANCHOR/i.test(n.name || ''));
  const hierarchy = nodes.map(n => Object.fromEntries(Object.entries(n).filter(([k])=>k!=='extras')));
  const extras = nodes.map(n=>n.extras || {});
  const animations = (doc.animations||[]).map(a=>({...a,samplers:a.samplers.map(s=>({...s,
    input:attribute(doc,bin,s.input), output:attribute(doc,bin,s.output)
  }))}));
  const skins = (doc.skins||[]).map(s=>s.inverseBindMatrices==null ? s : ({
    ...s,inverseBindMatrices:attribute(doc,bin,s.inverseBindMatrices)
  }));
  const hashes = {
    hierarchy:signature([doc.scene,doc.scenes,hierarchy]), nodeMetadata:signature(extras),
    animationsAndSkins:signature([animations,skins])
  };
  return {nodes:nodes.length,anchorNamedNodes:anchors.length,clips:animations.length,
    skins:skins.length,hashes,combined:signature(hashes)};
}
function messageKey(m) {
  return JSON.stringify([m.severity,m.code,m.pointer || '',m.message]);
}
function delta(older,newer,totals,details,asset) {
  const counts = [0,0,0,0], seen = new Map();
  for (const m of older) { const k=messageKey(m); seen.set(k,(seen.get(k)||0)+1); }
  for (const m of newer) {
    const key = messageKey(m);
    if (seen.get(key)) { seen.set(key,seen.get(key)-1); continue; }
    counts[m.severity]++;
    countIssue(totals,m);
    if(details && m.severity<=1) details.push({asset,code:m.code,severity:severities[m.severity],pointer:m.pointer,message:m.message});
  }
  return counts;
}

async function main() {
  if (validator.version()!==version) throw new Error('Use gltf-validator@'+version);
  const base = path.resolve(options['baseline-root']), release = path.resolve(options['release-root']);
  const old = readJson(path.join(base,'assets-r08.json'));
  const baseline = new Map(old.assets.map(a=>[a.id,a]));
  const manifestBytes = fs.readFileSync(path.join(release,'assets-r09.json'));
  const manifest = JSON.parse(manifestBytes);
  if (baseline.size!==129 || manifest.assets.length!==baseline.size ||
      new Set(manifest.assets.map(a=>a.id)).size!==baseline.size) throw new Error('Incomplete or duplicate catalogue');
  const expected = new Set(manifest.assets.map(a=>a.model));
  for (const root of [base,release]) {
    const files = modelFiles(path.join(root,'models')).map(f=>path.relative(root,f).split(path.sep).join('/'));
    if(files.length!==expected.size || files.some(f=>!expected.has(f))) throw new Error('Extra or missing models in '+root);
  }
  const byCode = Object.fromEntries(['r08','r09','introduced','resolved'].map(k=>[k,coverage()]));
  const assets=[], samples={}, newHigh=[], mismatches=[], auditedComponents=[];
  async function inspect(root,file,expectedHash,tag) {
    const bytes=fs.readFileSync(path.join(root,file));
    if(sha(bytes)!==expectedHash) throw new Error('Model hash mismatch '+file);
    const r=await validator.validateBytes(bytes,{uri:file,format:'glb',maxIssues:0,writeTimestamp:false,
      externalResourceFunction:uri=>{throw new Error('Unexpected external resource '+uri);}});
    if (r.issues.truncated) throw new Error('Truncated issue list for '+file);
    const counts=[0,0,0,0];
    for(const m of r.issues.messages) {
      counts[m.severity]++; countIssue(byCode[tag],m);
      samples[m.code] ??= {severity:severities[m.severity],message:m.message};
    }
    return {messages:r.issues.messages,counts,structure:structure(bytes)};
  }
  for(const a of manifest.assets) {
    const b=baseline.get(a.id);
    if(!b || b.model!==a.model || b.sha256!==a.r08Sha256) throw new Error('R08 identity mismatch for '+a.id);
    const prev=await inspect(base,a.model,b.sha256,'r08'), now=await inspect(release,a.model,a.sha256,'r09');
    if(prev.structure.combined!==now.structure.combined) mismatches.push({id:a.id,r08:prev.structure,r09:now.structure});
    const plus=delta(prev.messages,now.messages,byCode.introduced,newHigh,a.id);
    const minus=delta(now.messages,prev.messages,byCode.resolved,null,a.id);
    assets.push({id:a.id,r08:prev.counts,r09:now.counts,new:plus,removed:minus});
    if(a.id==='room' || /wellplate|adapter/i.test(a.id) || a.role==='adapter') {
      auditedComponents.push({id:a.id,r08GlbSha256:b.sha256,r09GlbSha256:a.sha256,
        trianglesR08:a.trianglesR08,trianglesR09:a.triangles,structureR08:prev.structure.combined,
        structureR09:now.structure.combined,nodes:now.structure.nodes,anchorNamedNodes:now.structure.anchorNamedNodes,
        clips:now.structure.clips,skins:now.structure.skins});
    }
  }
  const counts=Object.fromEntries(Object.entries(byCode).map(([tag,v])=>[tag,
    Object.fromEntries(severities.map(n=>[n,Object.values(v[n]).reduce((a,b)=>a+b,0)]))]));
  const result={validator:version,package:'KhronosGroup/glTF-Validator npm gltf-validator',format:'glb',maxIssues:0,
    ignoredIssues:[],severityOverrides:{},manifestSHA256:sha(manifestBytes),r08Commit:manifest.r08BaseCommit,
    comparedFilePairs:assets.length,counts,byCode,reportedMessages:samples,newErrorsOrWarnings:newHigh,
    deltaMatching:'Per asset, compare severity, message code, JSON pointer and complete message as multisets.',
    structure:{comparedFilePairs:assets.length,matchedFilePairs:assets.length-mismatches.length,
      compared:'Scene roots and every node property (including hierarchy, transforms, mesh bindings and extras), all animation channels, sampler payloads, skins and inverse bind matrices. Geometry and material payloads may be revised.',
      mismatches,auditedComponents},arrayOrder:severities,assets,
    reproduce:'Run node workbenches/flex-lab/lab09/review/validate-library.cjs --help from the repository root.'};
  const destination=path.resolve(options.report);
  fs.mkdirSync(path.dirname(destination),{recursive:true});
  const temp=destination+'.'+process.pid+'.tmp';
  fs.writeFileSync(temp,JSON.stringify(result,null,2)+'\n'); fs.renameSync(temp,destination);
  console.log(JSON.stringify({file:destination,compared:assets.length,manifestSHA256:result.manifestSHA256,counts,structureMismatches:mismatches.length}));
  if(counts.r09.error || mismatches.length) process.exitCode=1;
}
main().catch(err=>{console.error(err.message); process.exitCode=1;});
