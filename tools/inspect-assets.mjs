#!/usr/bin/env node
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const args = new Set(process.argv.slice(2))
const json = args.has('--json')
const write = args.has('--write')
const quiet = args.has('--quiet')
const sourceRoot = 'assets/models'
const generatedPath = 'assets/generated/asset-inspection.generated.json'

const report = inspectAssets()

if (write) {
  const absolute = path.join(repoRoot, generatedPath)
  fs.mkdirSync(path.dirname(absolute), { recursive: true })
  fs.writeFileSync(absolute, `${JSON.stringify(report, null, 2)}\n`)
}

if (json) console.log(JSON.stringify(report, null, 2))
else print(report)

process.exitCode = report.errors.length === 0 ? 0 : 1

function inspectAssets() {
  const assets = listModelGlbs().map(uri => inspectGlb(uri))
  const errors = assets.flatMap(asset => asset.detectedStatus.errors.map(message => ({
    uri: asset.uri,
    message,
  })))
  const warnings = assets.flatMap(asset => asset.detectedStatus.warnings.map(message => ({
    uri: asset.uri,
    message,
  })))

  return {
    schemaVersion: 1,
    generatedBy: 'tools/inspect-assets.mjs',
    generatedAt: new Date().toISOString(),
    sourceRoot,
    generatedPath,
    assetCount: assets.length,
    profileCounts: countBy(assets, asset => asset.profile),
    errors,
    warnings,
    assets,
  }
}

function inspectGlb(uri) {
  const absolute = path.join(repoRoot, 'assets', uri)
  const profile = profileFor(uri)

  try {
    const glb = readGlbJson(absolute)
    const parentByChild = makeParentIndex(glb.nodes ?? [])
    const rootCandidates = findRootCandidates(glb, parentByChild)
    const warnings = detectWarnings(glb, rootCandidates)

    return {
      uri,
      profile,
      rootCandidates,
      nodes: summarizeNodes(glb.nodes ?? [], parentByChild),
      meshes: summarizeMeshes(glb.meshes ?? []),
      materials: summarizeMaterials(glb.materials ?? []),
      animations: summarizeAnimations(glb.animations ?? []),
      detectedStatus: {
        readable: true,
        status: warnings.length === 0 ? 'ok' : 'warning',
        warnings,
        errors: [],
      },
    }
  } catch (error) {
    return {
      uri,
      profile,
      rootCandidates: [],
      nodes: [],
      meshes: [],
      materials: [],
      animations: [],
      detectedStatus: {
        readable: false,
        status: 'error',
        warnings: [],
        errors: [error instanceof Error ? error.message : String(error)],
      },
    }
  }
}

function findRootCandidates(glb, parentByChild) {
  const sceneNodeIndices = new Set(
    (glb.scenes ?? []).flatMap(scene => scene.nodes ?? [])
  )

  return (glb.nodes ?? [])
    .map((node, index) => ({
      index,
      name: node.name ?? null,
      hasMesh: node.mesh != null,
      childCount: (node.children ?? []).length,
      reasons: rootCandidateReasons(index, node, parentByChild, sceneNodeIndices),
    }))
    .filter(candidate => candidate.reasons.length > 0)
}

function rootCandidateReasons(index, node, parentByChild, sceneNodeIndices) {
  const reasons = []
  if (!parentByChild.has(index)) reasons.push('top-level-node')
  if (sceneNodeIndices.has(index)) reasons.push('scene-root')
  if (node.mesh == null && (node.children ?? []).length > 0) reasons.push('empty-group')
  return reasons
}

function summarizeNodes(nodes, parentByChild) {
  return nodes.map((node, index) => ({
    index,
    name: node.name ?? null,
    mesh: node.mesh ?? null,
    children: node.children ?? [],
    parents: parentByChild.get(index) ?? [],
    transform: {
      translation: node.translation ?? null,
      rotation: node.rotation ?? null,
      scale: node.scale ?? null,
      matrix: node.matrix ?? null,
    },
  }))
}

function summarizeMeshes(meshes) {
  return meshes.map((mesh, index) => ({
    index,
    name: mesh.name ?? null,
    primitiveCount: (mesh.primitives ?? []).length,
    materialIndices: Array.from(new Set(
      (mesh.primitives ?? [])
        .map(primitive => primitive.material)
        .filter(material => material != null)
    )).sort((a, b) => a - b),
  }))
}

function summarizeMaterials(materials) {
  return materials.map((material, index) => ({
    index,
    name: material.name ?? null,
    hasBaseColorTexture: material.pbrMetallicRoughness?.baseColorTexture != null,
    hasMetallicRoughnessTexture: material.pbrMetallicRoughness?.metallicRoughnessTexture != null,
    hasNormalTexture: material.normalTexture != null,
    alphaMode: material.alphaMode ?? 'OPAQUE',
    doubleSided: material.doubleSided === true,
  }))
}

function summarizeAnimations(animations) {
  return animations.map((animation, index) => ({
    index,
    name: animation.name ?? null,
    channelCount: (animation.channels ?? []).length,
    samplerCount: (animation.samplers ?? []).length,
    targetNodeIndices: Array.from(new Set(
      (animation.channels ?? [])
        .map(channel => channel.target?.node)
        .filter(node => node != null)
    )).sort((a, b) => a - b),
  }))
}

function detectWarnings(glb, rootCandidates) {
  const warnings = []
  if ((glb.nodes ?? []).length === 0) warnings.push('GLB contains no nodes.')
  if ((glb.meshes ?? []).length === 0) warnings.push('GLB contains no meshes.')
  if (rootCandidates.length === 0) warnings.push('No root candidates were detected.')
  return warnings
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
  const version = buffer.readUInt32LE(4)
  if (version !== 2) throw new Error(`Unsupported GLB version ${version}.`)

  let offset = 12
  while (offset + 8 <= buffer.length) {
    const length = buffer.readUInt32LE(offset)
    const type = buffer.readUInt32LE(offset + 4)
    offset += 8
    if (offset + length > buffer.length) throw new Error('GLB chunk length exceeds file size.')
    if (type === 0x4e4f534a) {
      const jsonChunk = buffer.toString('utf8', offset, offset + length).replace(/\0+$/g, '').trim()
      return JSON.parse(jsonChunk)
    }
    offset += length
  }

  throw new Error('GLB JSON chunk was not found.')
}

function listModelGlbs() {
  const root = path.join(repoRoot, sourceRoot)
  if (!fs.existsSync(root)) return []
  return listFiles(root)
    .filter(file => file.endsWith('.glb'))
    .map(file => path.relative(path.join(repoRoot, 'assets'), file).replace(/\\/g, '/'))
    .sort()
}

function listFiles(directory) {
  return fs.readdirSync(directory, { withFileTypes: true }).flatMap(entry => {
    const full = path.join(directory, entry.name)
    return entry.isDirectory() ? listFiles(full) : entry.isFile() ? [full] : []
  })
}

function profileFor(uri) {
  if (uri.startsWith('models/robots/')) return 'robot'
  if (uri.startsWith('models/tools/')) return 'tool'
  if (uri.startsWith('models/deck/')) return 'deck'
  if (uri.startsWith('models/labware/')) return 'labware'
  if (uri.startsWith('models/modules/')) return 'module'
  return 'generic-model'
}

function countBy(items, getKey) {
  return items.reduce((counts, item) => {
    const key = getKey(item)
    counts[key] = (counts[key] ?? 0) + 1
    return counts
  }, {})
}

function print(report) {
  if (!quiet) {
    for (const warning of report.warnings) console.warn(`WARN ${warning.uri}: ${warning.message}`)
    for (const error of report.errors) console.error(`ERROR ${error.uri}: ${error.message}`)
  }
  const profileSummary = Object.entries(report.profileCounts)
    .map(([profile, count]) => `${profile}:${count}`)
    .join(', ')
  const summary = `${report.assetCount} GLBs inspected (${profileSummary})`
  const line = `${report.errors.length === 0 ? 'PASS' : 'FAIL'} asset inspection: ${summary}`
  if (report.errors.length === 0) console.log(line)
  else console.error(line)
  if (write) console.log(`Wrote ${generatedPath}`)
}
