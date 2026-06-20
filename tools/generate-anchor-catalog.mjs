#!/usr/bin/env node
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const args = parseArgs(process.argv.slice(2))
const sourceRoot = normalizeSourceRoot(args.sourceRoot ?? 'assets/models')
const absoluteSourceRoot = path.resolve(repoRoot, sourceRoot)
const outputPath = args.out == null
  ? null
  : path.resolve(repoRoot, args.out)

if (args.help) {
  printHelp()
  process.exit(0)
}

const report = generateCatalog()

if (outputPath != null) {
  fs.mkdirSync(path.dirname(outputPath), { recursive: true })
  fs.writeFileSync(outputPath, `${JSON.stringify(report, null, 2)}\n`)
}

if (args.json || outputPath == null) console.log(JSON.stringify(report, null, 2))
else print(report)

process.exitCode = report.errors.length === 0 ? 0 : 1

function generateCatalog() {
  const files = listGlbFiles(absoluteSourceRoot)
  const assets = []
  const errors = []
  const warnings = []

  for (const file of files) {
    const uri = assetUriFor(file)
    try {
      const glb = readGlbJson(file)
      const nodes = glb.nodes ?? []
      const parentByChild = makeParentIndex(nodes)
      const rootIndex = findSemanticRootIndex(nodes, parentByChild)
      const rootNode = rootIndex == null ? null : nodes[rootIndex]
      const anchors = extractAnchors(nodes, parentByChild)
      const anchorGroups = extractAnchorGroups(nodes, anchors)
      const assetMetadata = collectAssetMetadata(rootNode)
      const asset = {
        uri,
        profile: profileFor(uri, assetMetadata),
        rootNodeName: rootNode?.name ?? null,
        source: anchorSource(anchors),
        assetMetadata,
        anchorGroups,
        summary: summarizeAnchors(anchors, anchorGroups, assetMetadata),
        anchors,
      }
      const assetWarnings = validateAssetAnchors(asset)
      warnings.push(...assetWarnings.map(message => ({ uri, message })))
      assets.push(asset)
    } catch (error) {
      errors.push({ uri, message: error instanceof Error ? error.message : String(error) })
      assets.push({
        uri,
        profile: profileFor(uri, {}),
        rootNodeName: null,
        source: 'unavailable',
        assetMetadata: {},
        anchorGroups: [],
        summary: emptySummary(),
        anchors: [],
      })
    }
  }

  return {
    schemaVersion: 1,
    generatedBy: 'tools/generate-anchor-catalog.mjs',
    generatedAt: new Date().toISOString(),
    sourceRoot,
    assets,
    errors,
    warnings,
  }
}

function assetUriFor(file) {
  const assetsRoot = path.join(repoRoot, 'assets')
  const relativeToAssets = path.relative(assetsRoot, file).replace(/\\/g, '/')
  if (!relativeToAssets.startsWith('..')) return relativeToAssets
  return path.relative(repoRoot, file).replace(/\\/g, '/')
}

function extractAnchors(nodes, parentByChild) {
  return nodes.flatMap((node, index) => {
    const name = node.name ?? ''
    const extras = node.extras ?? {}
    const role = typeof extras.fdt_role === 'string' ? extras.fdt_role : inferRole(name)
    const isAnchor = name.endsWith('_ANCHOR') || (role.includes('anchor') && !name.endsWith('_ANCHORS'))
    if (!isAnchor || node.mesh != null) return []

    const group = inferGroup(nodes, parentByChild, index)
    const position = readAnchorPosition(node)
    const anchor = {
      id: makeAnchorId(group, name),
      nodeName: name,
      role,
      group,
      position: position.position,
      source: position.source,
      extras,
    }
    if (typeof extras.fdt_well_name === 'string') anchor.wellName = extras.fdt_well_name
    if (isWellPoint(extras.fdt_well_point)) anchor.wellPoint = extras.fdt_well_point
    if (typeof extras.fdt_target_kind === 'string') anchor.targetKind = extras.fdt_target_kind
    if (typeof extras.fdt_target_key === 'string') anchor.targetKey = extras.fdt_target_key
    if (typeof extras.fdt_gripper_offset_profile === 'string') anchor.gripperOffsetProfile = extras.fdt_gripper_offset_profile
    if (typeof extras.fdt_gripper_offset_action === 'string') anchor.gripperOffsetAction = extras.fdt_gripper_offset_action
    return [anchor]
  })
}

function extractAnchorGroups(nodes, anchors) {
  const anchorsByGroup = new Map()
  anchors.forEach(anchor => anchorsByGroup.set(anchor.group, (anchorsByGroup.get(anchor.group) ?? 0) + 1))

  const groups = nodes
    .filter(node => typeof node.name === 'string' && node.name.endsWith('_ANCHORS') && node.mesh == null)
    .map(node => ({
      name: node.name,
      role: typeof node.extras?.fdt_role === 'string' ? node.extras.fdt_role : 'anchor_group',
      source: typeof node.extras?.fdt_source === 'string' ? node.extras.fdt_source : 'unspecified',
      anchorCount: anchorsByGroup.get(node.name) ?? 0,
      extras: node.extras ?? {},
    }))

  for (const [groupName, anchorCount] of anchorsByGroup) {
    if (!groups.some(group => group.name === groupName)) {
      groups.push({ name: groupName, role: 'implicit_anchor_group', source: 'inferred', anchorCount, extras: {} })
    }
  }

  return groups.sort((a, b) => a.name.localeCompare(b.name))
}

function collectAssetMetadata(rootNode) {
  if (rootNode?.extras == null) return {}
  return Object.fromEntries(
    Object.entries(rootNode.extras)
      .filter(([key]) => key.startsWith('fdt_'))
      .sort(([a], [b]) => a.localeCompare(b))
  )
}

function summarizeAnchors(anchors, anchorGroups, assetMetadata) {
  const groupNames = new Set(anchorGroups.map(group => group.name))
  const missingRequiredGroups = requiredGroupsFor(assetMetadata)
    .filter(group => !groupNames.has(group))

  return {
    anchorCount: anchors.length,
    anchorGroupCount: anchorGroups.length,
    frameAnchorCount: anchors.filter(anchor => anchor.group === 'FRAME_ANCHORS').length,
    wellAnchorCount: anchors.filter(anchor => anchor.group === 'WELL_ANCHORS').length,
    stackAnchorCount: anchors.filter(anchor => anchor.group === 'STACK_ANCHORS').length,
    gripperAnchorCount: anchors.filter(anchor => anchor.group === 'GRIPPER_ANCHORS').length,
    explicitPositionCount: anchors.filter(anchor => anchor.source === 'fdt-position-mm').length,
    generatedFromOfficialData: assetMetadata.fdt_source === 'opentrons_shared_data',
    missingRequiredGroups,
  }
}

function emptySummary() {
  return {
    anchorCount: 0,
    anchorGroupCount: 0,
    frameAnchorCount: 0,
    wellAnchorCount: 0,
    stackAnchorCount: 0,
    gripperAnchorCount: 0,
    explicitPositionCount: 0,
    generatedFromOfficialData: false,
    missingRequiredGroups: [],
  }
}

function requiredGroupsFor(assetMetadata) {
  if (assetMetadata.fdt_asset_kind === 'official_labware_template') {
    return ['FRAME_ANCHORS', 'WELL_ANCHORS', 'STACK_ANCHORS', 'GRIPPER_ANCHORS']
  }
  return []
}

function readAnchorPosition(node) {
  const explicit = parseFdtPosition(node.extras?.fdt_position_mm)
  if (explicit != null) {
    return {
      source: 'fdt-position-mm',
      position: { frame: 'asset-local-mm', ...explicit },
    }
  }
  const translation = Array.isArray(node.translation) ? node.translation : [0, 0, 0]
  return {
    source: 'gltf-translation',
    position: {
      frame: 'gltf-meter',
      x: Number(translation[0] ?? 0),
      y: Number(translation[1] ?? 0),
      z: Number(translation[2] ?? 0),
    },
  }
}

function parseFdtPosition(value) {
  if (typeof value !== 'string') return null
  const parts = value.split(',').map(part => Number(part.trim()))
  if (parts.length !== 3 || parts.some(part => !Number.isFinite(part))) return null
  return { x: parts[0], y: parts[1], z: parts[2] }
}

function inferGroup(nodes, parentByChild, nodeIndex) {
  const visited = new Set()
  let current = nodeIndex
  while (!visited.has(current)) {
    visited.add(current)
    const parents = parentByChild.get(current) ?? []
    if (parents.length === 0) break
    const parent = parents[0]
    const name = nodes[parent]?.name ?? ''
    if (name.endsWith('_ANCHORS')) return name
    current = parent
  }
  return 'UNGROUPED_ANCHORS'
}

function makeAnchorId(group, nodeName) {
  const cleanGroup = group.replace(/_ANCHORS$/, '').toLowerCase().replace(/[^a-z0-9]+/g, ':').replace(/^:+|:+$/g, '')
  const cleanName = nodeName.replace(/_ANCHOR$/, '').toLowerCase().replace(/[^a-z0-9]+/g, ':').replace(/^:+|:+$/g, '')
  return cleanGroup.length > 0 ? `${cleanGroup}:${cleanName}` : cleanName
}

function inferRole(name) {
  return name.endsWith('_ANCHOR') ? 'semantic_anchor' : 'unknown'
}

function isWellPoint(value) {
  return value === 'bottom' || value === 'center' || value === 'top'
}

function validateAssetAnchors(asset) {
  const warnings = []
  const duplicateIds = duplicates(asset.anchors.map(anchor => anchor.id))
  duplicateIds.forEach(id => warnings.push(`Duplicate anchor id '${id}'.`))

  if (asset.profile === 'labware' && asset.anchors.length === 0) {
    warnings.push('Labware asset has no semantic anchors; rebuild it from the current labware template generator.')
  }

  if (asset.assetMetadata.fdt_asset_kind === 'official_labware_template') {
    asset.summary.missingRequiredGroups.forEach(group => warnings.push(`Official labware template is missing ${group}.`))
    const nodeNames = new Set(asset.anchors.map(anchor => anchor.nodeName))
    for (const nodeName of ['LABWARE_ORIGIN_ANCHOR', 'SLOT_ORIGIN_ANCHOR', 'BOUNDS_MAX_ANCHOR', 'TOP_CENTER_ANCHOR']) {
      if (!nodeNames.has(nodeName)) warnings.push(`Official labware template is missing ${nodeName}.`)
    }
    if (Number(asset.assetMetadata.fdt_well_count ?? 0) > 0 && !nodeNames.has('WELL_A1_ANCHOR')) {
      warnings.push('Official labware template has wells but is missing WELL_A1_ANCHOR.')
    }
  }

  asset.anchors
    .filter(anchor => anchor.source !== 'fdt-position-mm')
    .forEach(anchor => warnings.push(`Anchor '${anchor.nodeName}' has no fdt_position_mm; using raw GLB transform.`))
  return warnings
}

function duplicates(values) {
  const seen = new Set()
  const repeated = new Set()
  values.forEach(value => {
    if (seen.has(value)) repeated.add(value)
    seen.add(value)
  })
  return Array.from(repeated).sort()
}

function anchorSource(anchors) {
  if (anchors.length === 0) return 'unavailable'
  const sources = new Set(anchors.map(anchor => anchor.source))
  if (sources.size > 1) return 'mixed'
  return sources.has('fdt-position-mm') ? 'glb-extras' : 'glb-node-transform'
}

function findSemanticRootIndex(nodes, parentByChild) {
  const explicitIndex = nodes.findIndex(node => typeof node.extras?.fdt_asset_kind === 'string')
  if (explicitIndex >= 0) return explicitIndex
  const rootIndex = nodes.findIndex((node, index) => node.mesh == null && !parentByChild.has(index) && (node.children ?? []).length > 0)
  return rootIndex >= 0 ? rootIndex : null
}

function makeParentIndex(nodes) {
  const parentByChild = new Map()
  nodes.forEach((node, parentIndex) => {
    for (const childIndex of node.children ?? []) {
      const parents = parentByChild.get(childIndex) ?? []
      parents.push(parentIndex)
      parentByChild.set(childIndex, parents)
    }
  })
  return parentByChild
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
    if (type === 0x4e4f534a) {
      return JSON.parse(buffer.toString('utf8', offset, offset + length).replace(/\0+$/g, '').trim())
    }
    offset += length
  }
  throw new Error('GLB JSON chunk was not found.')
}

function listGlbFiles(root) {
  if (!fs.existsSync(root)) return []
  return listFiles(root).filter(file => file.endsWith('.glb')).sort()
}

function listFiles(directory) {
  return fs.readdirSync(directory, { withFileTypes: true }).flatMap(entry => {
    const full = path.join(directory, entry.name)
    return entry.isDirectory() ? listFiles(full) : entry.isFile() ? [full] : []
  })
}

function profileFor(uri, assetMetadata) {
  if (assetMetadata.fdt_asset_kind === 'official_labware_template') return 'labware'
  if (uri.startsWith('models/robots/')) return 'robot'
  if (uri.startsWith('models/tools/')) return 'tool'
  if (uri.startsWith('models/deck/')) return 'deck'
  if (uri.startsWith('models/labware/') || uri.includes('/labware/')) return 'labware'
  if (uri.startsWith('models/modules/')) return 'module'
  return 'generic-model'
}

function normalizeSourceRoot(value) {
  return value.replace(/\\/g, '/').replace(/^\.\//, '').replace(/\/$/, '')
}

function parseArgs(argv) {
  const parsed = {}
  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index]
    if (arg === '--') continue
    if (arg === '--help' || arg === '-h') parsed.help = true
    else if (arg === '--json') parsed.json = true
    else if (arg === '--source-root') parsed.sourceRoot = readValue(argv, ++index, arg)
    else if (arg === '--out') parsed.out = readValue(argv, ++index, arg)
    else throw new Error(`Unknown argument: ${arg}`)
  }
  return parsed
}

function readValue(argv, index, flag) {
  const value = argv[index]
  if (value == null || value.startsWith('--')) throw new Error(`Expected a value after ${flag}.`)
  return value
}

function print(report) {
  const assetCount = report.assets.length
  const anchorCount = report.assets.reduce((count, asset) => count + asset.anchors.length, 0)
  const groupCount = report.assets.reduce((count, asset) => count + asset.anchorGroups.length, 0)
  console.log(`Generated anchor catalog: ${assetCount} assets, ${anchorCount} anchors, ${groupCount} groups`)
  if (outputPath != null) console.log(`Wrote ${path.relative(repoRoot, outputPath).replace(/\\/g, '/')}`)
  report.warnings.forEach(warning => console.warn(`WARN ${warning.uri}: ${warning.message}`))
  report.errors.forEach(error => console.error(`ERROR ${error.uri}: ${error.message}`))
}

function printHelp() {
  console.log(`Generate a GLB semantic anchor catalog.

Usage:
  node tools/generate-anchor-catalog.mjs --source-root assets/models --out assets/generated/asset-anchor-catalog.generated.json
  node tools/generate-anchor-catalog.mjs --source-root assets/models --json

Options:
  --source-root <path>  Directory to scan. Defaults to assets/models.
  --out <path>         Optional output JSON path.
  --json               Print JSON to stdout.
`)
}
