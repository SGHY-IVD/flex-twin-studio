#!/usr/bin/env node
import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const args = parseArgs(process.argv.slice(2))

if (args.help) {
  printHelp()
  process.exit(0)
}

const report = args.catalog == null
  ? generateCatalog(args.sourceRoot ?? 'assets/models')
  : readCatalog(args.catalog)
const audit = validateCatalog(report, { strict: args.strict === true })

if (args.json) console.log(JSON.stringify(audit, null, 2))
else print(audit)

process.exitCode = audit.errors.length === 0 ? 0 : 1

function generateCatalog(sourceRoot) {
  const script = path.join(repoRoot, 'tools', 'generate-anchor-catalog.mjs')
  const tempPath = path.join(repoRoot, '.tmp', 'anchor-catalog-audit.generated.json')
  fs.mkdirSync(path.dirname(tempPath), { recursive: true })
  const result = spawnSync(process.execPath, [script, '--source-root', sourceRoot, '--out', path.relative(repoRoot, tempPath).replace(/\\/g, '/')], {
    cwd: repoRoot,
    encoding: 'utf8',
  })
  if (result.status !== 0) {
    throw new Error(`Anchor catalog generation failed.\n${result.stderr}\n${result.stdout}`)
  }
  return JSON.parse(fs.readFileSync(tempPath, 'utf8'))
}

function readCatalog(catalogPath) {
  const resolved = path.resolve(repoRoot, catalogPath)
  return JSON.parse(fs.readFileSync(resolved, 'utf8'))
}

function validateCatalog(catalog, options) {
  const errors = []
  const warnings = []

  if (catalog?.schemaVersion !== 1) errors.push(issue('<catalog>', 'schema', 'schemaVersion must be 1.'))
  if (typeof catalog?.generatedBy !== 'string' || catalog.generatedBy.length === 0) errors.push(issue('<catalog>', 'schema', 'generatedBy is required.'))
  if (typeof catalog?.generatedAt !== 'string' || catalog.generatedAt.length === 0) errors.push(issue('<catalog>', 'schema', 'generatedAt is required.'))
  if (typeof catalog?.sourceRoot !== 'string' || catalog.sourceRoot.length === 0) errors.push(issue('<catalog>', 'schema', 'sourceRoot is required.'))
  if (!Array.isArray(catalog?.assets)) errors.push(issue('<catalog>', 'schema', 'assets must be an array.'))

  for (const generationError of catalog?.errors ?? []) {
    errors.push(issue(generationError.uri ?? '<unknown>', 'generation', generationError.message ?? 'Catalog generator reported an error.'))
  }

  for (const warning of catalog?.warnings ?? []) {
    warnings.push(issue(warning.uri ?? '<unknown>', 'generator-warning', warning.message ?? 'Catalog generator reported a warning.'))
  }

  for (const asset of catalog?.assets ?? []) {
    validateAsset(asset, errors, warnings, options)
  }

  return {
    strict: options.strict,
    sourceRoot: catalog?.sourceRoot ?? null,
    assets: Array.isArray(catalog?.assets) ? catalog.assets.length : 0,
    anchors: Array.isArray(catalog?.assets) ? catalog.assets.reduce((count, asset) => count + (asset.anchors?.length ?? 0), 0) : 0,
    officialAssets: Array.isArray(catalog?.assets)
      ? catalog.assets.filter(asset => asset.assetMetadata?.fdt_source === 'opentrons_shared_data').length
      : 0,
    errors,
    warnings,
  }
}

function validateAsset(asset, errors, warnings, options) {
  const uri = asset?.uri ?? '<missing-uri>'
  if (typeof asset?.uri !== 'string' || !asset.uri.endsWith('.glb')) errors.push(issue(uri, 'asset', 'uri must be a .glb string.'))
  if (!Array.isArray(asset?.anchors)) errors.push(issue(uri, 'asset', 'anchors must be an array.'))
  if (!Array.isArray(asset?.anchorGroups)) errors.push(issue(uri, 'asset', 'anchorGroups must be an array.'))
  if (asset?.summary == null || typeof asset.summary !== 'object') errors.push(issue(uri, 'asset', 'summary is required.'))

  const anchors = Array.isArray(asset?.anchors) ? asset.anchors : []
  const duplicateIds = duplicates(anchors.map(anchor => anchor.id))
  duplicateIds.forEach(id => errors.push(issue(uri, 'anchor', `Duplicate anchor id '${id}'.`)))

  anchors.forEach(anchor => validateAnchor(uri, anchor, errors, warnings, options))

  if (asset?.assetMetadata?.fdt_asset_kind === 'official_labware_template') {
    validateOfficialLabwareAsset(uri, asset, errors, warnings, options)
  } else if (asset?.profile === 'labware' && anchors.length === 0) {
    const target = options.strict ? errors : warnings
    target.push(issue(uri, 'migration', 'Labware GLB has no semantic anchors. Rebuild it from the current generator or migrate the .blend source.'))
  }
}

function validateAnchor(uri, anchor, errors, warnings, options) {
  if (typeof anchor?.id !== 'string' || anchor.id.length === 0) errors.push(issue(uri, 'anchor', 'Anchor id is required.'))
  if (typeof anchor?.nodeName !== 'string' || !anchor.nodeName.endsWith('_ANCHOR')) errors.push(issue(uri, 'anchor', `Anchor node '${anchor?.nodeName}' should end with _ANCHOR.`))
  if (typeof anchor?.group !== 'string' || anchor.group.length === 0) errors.push(issue(uri, 'anchor', `Anchor '${anchor?.nodeName}' group is required.`))
  if (anchor?.source !== 'fdt-position-mm') {
    const target = options.strict ? errors : warnings
    target.push(issue(uri, 'anchor-position', `Anchor '${anchor?.nodeName}' should use fdt_position_mm instead of raw GLB translation.`))
  }
  const position = anchor?.position
  if (position == null || !Number.isFinite(position.x) || !Number.isFinite(position.y) || !Number.isFinite(position.z)) {
    errors.push(issue(uri, 'anchor-position', `Anchor '${anchor?.nodeName}' has invalid position.`))
  }
}

function validateOfficialLabwareAsset(uri, asset, errors, warnings, options) {
  const anchors = asset.anchors ?? []
  const groups = new Set((asset.anchorGroups ?? []).map(group => group.name))
  for (const group of ['FRAME_ANCHORS', 'WELL_ANCHORS', 'STACK_ANCHORS', 'GRIPPER_ANCHORS']) {
    if (!groups.has(group)) errors.push(issue(uri, 'official-anchor-group', `Official labware template is missing ${group}.`))
  }

  const nodeNames = new Set(anchors.map(anchor => anchor.nodeName))
  for (const nodeName of ['LABWARE_ORIGIN_ANCHOR', 'SLOT_ORIGIN_ANCHOR', 'BOUNDS_MIN_ANCHOR', 'BOUNDS_MAX_ANCHOR', 'TOP_CENTER_ANCHOR']) {
    if (!nodeNames.has(nodeName)) errors.push(issue(uri, 'official-anchor', `Official labware template is missing ${nodeName}.`))
  }

  const wellCount = Number(asset.assetMetadata?.fdt_well_count ?? 0)
  if (wellCount > 0) {
    for (const nodeName of ['WELL_A1_ANCHOR', 'WELL_A1_CENTER_ANCHOR', 'WELL_A1_TOP_ANCHOR']) {
      if (!nodeNames.has(nodeName)) errors.push(issue(uri, 'well-anchor', `Official labware template is missing ${nodeName}.`))
    }
  }

  for (const nodeName of ['GRIP_NEG_X_FACE_ANCHOR', 'GRIP_POS_X_FACE_ANCHOR']) {
    if (nodeNames.has(nodeName)) errors.push(issue(uri, 'gripper-anchor', `Official labware template still has legacy X-face gripper anchor ${nodeName}. Use local Y-face anchors.`))
  }

  if (asset.assetMetadata?.fdt_gripper_compatible !== false && asset.assetMetadata?.fdt_has_grip_height === true) {
    for (const nodeName of ['GRIP_CENTER_ANCHOR', 'GRIP_NEG_Y_FACE_ANCHOR', 'GRIP_POS_Y_FACE_ANCHOR']) {
      if (!nodeNames.has(nodeName)) errors.push(issue(uri, 'gripper-anchor', `Official labware template is missing ${nodeName}.`))
    }
  }

  const expectedWellAnchors = wellCount * 3
  const generatedWellAnchors = anchors.filter(anchor => anchor.group === 'WELL_ANCHORS' && anchor.nodeName.endsWith('_ANCHOR')).length
  const maxGenerated = Number(asset.anchorGroups?.find(group => group.name === 'WELL_ANCHORS')?.extras?.fdt_generated_well_count ?? wellCount)
  if (maxGenerated === wellCount && expectedWellAnchors !== generatedWellAnchors) {
    warnings.push(issue(uri, 'well-anchor', `Expected ${expectedWellAnchors} well anchors from ${wellCount} wells, found ${generatedWellAnchors}.`))
  }

  const missingGroups = asset.summary?.missingRequiredGroups ?? []
  missingGroups.forEach(group => errors.push(issue(uri, 'summary', `Summary reports missing required group ${group}.`)))

  if (options.strict && anchors.some(anchor => anchor.source !== 'fdt-position-mm')) {
    errors.push(issue(uri, 'official-anchor-position', 'Official labware anchors must all preserve fdt_position_mm.'))
  }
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

function issue(uri, kind, message) {
  return { uri, kind, message }
}

function parseArgs(argv) {
  const parsed = {}
  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index]
    if (arg === '--') continue
    if (arg === '--help' || arg === '-h') parsed.help = true
    else if (arg === '--json') parsed.json = true
    else if (arg === '--strict') parsed.strict = true
    else if (arg === '--catalog') parsed.catalog = readValue(argv, ++index, arg)
    else if (arg === '--source-root') parsed.sourceRoot = readValue(argv, ++index, arg)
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
  for (const warning of report.warnings) console.warn(format('WARN', warning))
  for (const error of report.errors) console.error(format('ERROR', error))
  const summary = `${report.assets} assets, ${report.anchors} anchors, ${report.officialAssets} official-data assets, ${report.warnings.length} warnings, ${report.errors.length} errors`
  const line = `${report.errors.length === 0 ? 'PASS' : 'FAIL'} anchor catalog audit (${summary})`
  if (report.errors.length === 0) console.log(line)
  else console.error(line)
}

function format(level, item) {
  return `${level} [${item.kind}] ${item.uri}: ${item.message}`
}

function printHelp() {
  console.log(`Validate generated semantic anchor catalog data.

Usage:
  node tools/validate-anchor-catalog.mjs --source-root assets/models
  node tools/validate-anchor-catalog.mjs --catalog assets/generated/asset-anchor-catalog.generated.json --strict

Options:
  --source-root <path>  Generate and validate a catalog from a GLB directory. Defaults to assets/models.
  --catalog <path>     Validate an existing generated catalog JSON file.
  --strict             Treat migration warnings as errors.
  --json               Print JSON report.
`)
}
