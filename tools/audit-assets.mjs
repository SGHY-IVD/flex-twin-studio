#!/usr/bin/env node
import fs from 'node:fs'
import { createHash } from 'node:crypto'
import { isDeepStrictEqual } from 'node:util'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { materialSlotSet } from './material-archetypes.mjs'

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const args = new Set(process.argv.slice(2))
const strict = args.has('--strict')
const json = args.has('--json')
const quiet = args.has('--quiet')
const semanticPrefixes = ['models/robots/', 'models/tools/', 'models/deck/']
const allowedMaterialSlots = materialSlotSet()

const stageRoot = path.join(repoRoot, 'workbenches/flex-lab/lab12')
const deck = JSON.parse(fs.readFileSync(path.join(stageRoot, 'stage-assets.json'), 'utf8')).groups.deckFixtures
const stageOnly = args.has('--deck-stage')

const report = audit()
if (json) console.log(JSON.stringify(report, null, 2))
else print(report)
process.exitCode = report.errors.length === 0 ? 0 : 1

function audit() {
  const errors = []
  const warnings = []
  const assets = readAssets(errors).filter(asset => !stageOnly || Object.hasOwn(deck.applicationAliases, asset.uri)).sort((a, b) => a.key.localeCompare(b.key))
  const registeredUris = new Set(assets.flatMap(asset => asset.uri == null ? [] : [asset.uri]))
  const seenKeys = new Set()

  for (const asset of assets) {
    if (seenKeys.has(asset.key)) errors.push(makeIssue('registry', asset, `Duplicate asset key '${asset.key}'.`))
    seenKeys.add(asset.key)
    if (asset.uri == null) continue

    validateUri(asset, errors, warnings)
    const absolute = path.join(repoRoot, 'assets', asset.uri)
    if (!fs.existsSync(absolute)) {
      errors.push(makeIssue('file', asset, `Registered file is missing: assets/${asset.uri}`))
      continue
    }

    let glb
    try { glb = readGlbJson(absolute) }
    catch (error) {
      errors.push(makeIssue('glb', asset, error instanceof Error ? error.message : String(error)))
      continue
    }

    validateRoot(asset, glb, errors)
    if (Object.hasOwn(deck.applicationAliases, asset.uri)) validateStageAlias(asset, glb, absolute, errors)
    else validateNames(asset, glb, strict ? errors : warnings)
  }

  for (const uri of Object.keys(deck.applicationAliases)) {
    if (!registeredUris.has(uri)) errors.push(makeIssue('registry', { key: '<stage>', uri }, 'Published deck alias is absent from device manifest.'))
  }
  for (const uri of listModelGlbs()) {
    if (stageOnly && !Object.hasOwn(deck.applicationAliases, uri)) continue
    if (!registeredUris.has(uri)) {
      const target = strict ? errors : warnings
      target.push(makeIssue('registry', { key: '<unregistered>', uri }, `GLB is not registered in a device asset manifest: assets/${uri}`))
    }
  }

  return { strict, registeredAssets: assets.length, registeredGlbs: registeredUris.size, modelGlbs: listModelGlbs().length, errors, warnings }
}

// Accepted fixtures preserve public node/material identifiers used by downstream animations and palettes.
// Validate the entire alias against its approved LOD, including binary data, before accepting those names.
function validateStageAlias(asset, glb, absolute, errors) {
  const name = deck.applicationAliases[asset.uri]
  const source = path.join(stageRoot, 'deck_assets/GLB', name)
  try {
    const bytes = fs.readFileSync(source)
    const hash = createHash('sha256').update(bytes).digest('hex')
    if (hash !== deck.approval.productSHA256[name]) throw Error('Source differs from approved product')
    const expected = readGlbJson(source)
    const root = expected.nodes[expected.scenes[expected.scene].nodes[0]]
    const children = root.children
    root.children = [expected.nodes.length]
    expected.nodes.push({ name: 'REGISTERED_TILE_ASSEMBLY', translation: [.004212, 0, -.005212], children })
    const actual = fs.readFileSync(absolute)
    const binChunk = buffer => buffer.subarray(20 + buffer.readUInt32LE(12))
    if (!isDeepStrictEqual(expected, glb) || !binChunk(bytes).equals(binChunk(actual))) {
      throw Error('Model differs from the registered LOD1 or its application placement')
    }
  } catch (error) {
    errors.push(makeIssue('stage', asset, error.message))
  }
}

function readAssets(errors) {
  const flexPath = path.join(repoRoot, 'src/devices/flex/flexDefinitions.ts')
  const labwarePath = path.join(repoRoot, 'src/devices/flex/flexLabwareModelManifest.ts')
  const flex = fs.readFileSync(flexPath, 'utf8')
  const labware = fs.readFileSync(labwarePath, 'utf8')
  return [
    ...extractLiteralAssets(flex),
    ...extractLabwareAssets(labware, errors),
  ]
}

function extractLiteralAssets(source) {
  const assets = []
  const pattern = /\{\s*\n\s*key:\s*'([^']+)'[\s\S]*?\n\s*\},/g
  for (const match of source.matchAll(pattern)) {
    const block = match[0]
    const key = match[1]
    const uri = literal(block, 'uri')
    assets.push({ key, uri, rootNodeName: literal(block, 'rootNodeName'), profile: profileFor(uri) })
  }
  return assets
}

function extractLabwareAssets(source, errors) {
  const match = source.match(/FLEX_LABWARE_MODEL_LOAD_NAMES\s*=\s*\[([\s\S]*?)\]\s*as const/)
  if (match == null) {
    errors.push(makeIssue('registry', { key: '<labware-manifest>' }, 'Could not find FLEX_LABWARE_MODEL_LOAD_NAMES.'))
    return []
  }
  return Array.from(match[1].matchAll(/'([^']+)'/g)).map(item => {
    const loadName = item[1]
    return { key: `official.labware.model.${loadName}`, uri: `models/labware/${loadName}.glb`, profile: 'generated-labware' }
  })
}

function literal(block, property) {
  return block.match(new RegExp(`${property}:\\s*'([^']+)'`))?.[1]
}

function profileFor(uri) {
  if (uri == null) return 'fallback-only'
  if (semanticPrefixes.some(prefix => uri.startsWith(prefix))) return 'semantic-device'
  if (uri.startsWith('models/labware/')) return 'generated-labware'
  return 'generic-model'
}

function validateUri(asset, errors, warnings) {
  if (asset.uri.includes('..') || path.isAbsolute(asset.uri)) errors.push(makeIssue('path', asset, 'URI must be relative under assets/.'))
  if (!asset.uri.endsWith('.glb')) errors.push(makeIssue('path', asset, 'URI must point to a .glb file.'))
  if (asset.uri.includes('\\')) errors.push(makeIssue('path', asset, 'URI must use forward slashes.'))
  if (/\s/.test(asset.uri)) errors.push(makeIssue('path', asset, 'URI must not contain whitespace.'))
  const fileName = path.basename(asset.uri)
  if (!/^[a-z0-9][a-z0-9_.-]*\.glb$/.test(fileName)) errors.push(makeIssue('path', asset, `File name must be lowercase ASCII: ${fileName}`))
  if (asset.profile === 'semantic-device' && !/^[a-z0-9]+(?:_[a-z0-9]+)*\.glb$/.test(fileName)) warnings.push(makeIssue('path', asset, `Semantic file name should use lower snake case: ${fileName}`))
}

function validateRoot(asset, glb, errors) {
  if (asset.profile === 'semantic-device' && asset.rootNodeName == null) {
    errors.push(makeIssue('root', asset, 'Semantic device asset must declare rootNodeName.'))
    return
  }
  if (asset.rootNodeName == null) return
  const roots = (glb.nodes ?? []).filter(node => node.name === asset.rootNodeName)
  if (roots.length === 0) errors.push(makeIssue('root', asset, `rootNodeName '${asset.rootNodeName}' was not found in GLB nodes.`))
  if (roots.length > 1) errors.push(makeIssue('root', asset, `rootNodeName '${asset.rootNodeName}' appears ${roots.length} times.`))
  for (const root of roots) {
    if (root.mesh != null) errors.push(makeIssue('root', asset, `Semantic root '${asset.rootNodeName}' must be an empty/group node.`))
  }
}

function validateNames(asset, glb, target) {
  if (asset.profile !== 'semantic-device') return
  if (!upperSnake(asset.rootNodeName)) target.push(makeIssue('root', asset, `rootNodeName should be uppercase snake case: ${asset.rootNodeName}`))

  ;(glb.nodes ?? []).forEach((node, index) => {
    if (blank(node.name)) return target.push(makeIssue('node', asset, `Node ${index} is unnamed.`))
    if (blenderSuffix(node.name)) target.push(makeIssue('node', asset, `Node '${node.name}' contains a Blender numeric suffix.`))
    if (!upperSnake(node.name)) target.push(makeIssue('node', asset, `Node '${node.name}' should be uppercase snake case.`))
    if (node.mesh != null && !node.name.endsWith('_MESH')) target.push(makeIssue('node', asset, `Mesh object node '${node.name}' should end with _MESH.`))
  })

  ;(glb.meshes ?? []).forEach((mesh, index) => {
    if (blank(mesh.name)) return target.push(makeIssue('mesh', asset, `Mesh data ${index} is unnamed.`))
    if (blenderSuffix(mesh.name)) target.push(makeIssue('mesh', asset, `Mesh data '${mesh.name}' contains a Blender numeric suffix.`))
    if (!upperSnake(mesh.name.replace(/\.\d+$/, ''))) target.push(makeIssue('mesh', asset, `Mesh data '${mesh.name}' should use uppercase semantic naming.`))
  })

  ;(glb.materials ?? []).forEach((material, index) => {
    if (blank(material.name)) return target.push(makeIssue('material', asset, `Material ${index} is unnamed.`))
    if (blenderSuffix(material.name)) target.push(makeIssue('material', asset, `Material '${material.name}' contains a Blender numeric suffix.`))
    if (!semanticMaterial(material.name)) target.push(makeIssue('material', asset, `Material '${material.name}' should be one of the project material archetype slots.`))
  })
}

function readGlbJson(file) {
  const buffer = fs.readFileSync(file)
  if (buffer.toString('utf8', 0, 4) !== 'glTF') throw new Error('File is not a binary GLB asset.')
  if (buffer.readUInt32LE(4) !== 2) throw new Error(`Unsupported GLB version ${buffer.readUInt32LE(4)}.`)
  let offset = 12
  while (offset + 8 <= buffer.length) {
    const length = buffer.readUInt32LE(offset)
    const type = buffer.readUInt32LE(offset + 4)
    offset += 8
    if (offset + length > buffer.length) throw new Error('GLB chunk length exceeds file size.')
    if (type === 0x4e4f534a) return JSON.parse(buffer.toString('utf8', offset, offset + length).replace(/\0+$/g, '').trim())
    offset += length
  }
  throw new Error('GLB JSON chunk was not found.')
}

function listModelGlbs() {
  const root = path.join(repoRoot, 'assets/models')
  if (!fs.existsSync(root)) return []
  return listFiles(root).filter(file => file.endsWith('.glb')).map(file => path.relative(path.join(repoRoot, 'assets'), file).replace(/\\/g, '/')).sort()
}

function listFiles(directory) {
  return fs.readdirSync(directory, { withFileTypes: true }).flatMap(entry => {
    const full = path.join(directory, entry.name)
    return entry.isDirectory() ? listFiles(full) : entry.isFile() ? [full] : []
  })
}

function upperSnake(value) { return typeof value === 'string' && /^[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*$/.test(value) }
function blenderSuffix(value) { return /\.\d{3}$/.test(value) }
function blank(value) { return value == null || value === '' }
function semanticMaterial(value) { return allowedMaterialSlots.has(value) }
function makeIssue(kind, asset, message) { return { kind, assetKey: asset.key, uri: asset.uri, message } }

function print(report) {
  if (!quiet) {
    for (const warning of report.warnings) console.warn(format('WARN', warning))
    for (const error of report.errors) console.error(format('ERROR', error))
  }
  const summary = `${report.registeredAssets} assets, ${report.registeredGlbs} registered GLBs, ${report.modelGlbs} GLB files, ${report.warnings.length} warnings, ${report.errors.length} errors`
  const line = `${report.errors.length === 0 ? 'PASS' : 'FAIL'} asset audit (${summary})`
  if (report.errors.length === 0) console.log(line)
  else console.error(line)
}

function format(level, issue) {
  const where = issue.uri == null ? issue.assetKey : `${issue.assetKey} -> assets/${issue.uri}`
  return `${level} [${issue.kind}] ${where}: ${issue.message}`
}
