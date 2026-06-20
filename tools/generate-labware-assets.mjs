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

const loadNames = selectLoadNames(args)
if (loadNames.length === 0) fail('No labware load names were selected.')

const sourceDir = path.resolve(repoRoot, args.sourceDir ?? 'assets/source/blender/labware')
const modelDir = path.resolve(repoRoot, args.modelDir ?? 'assets/models/labware')
const meshMode = args.meshMode ?? 'draft'
const maxWellAnchors = args.maxWellAnchors ?? '384'

console.log(`Labware asset batch: ${loadNames.length} loadNames`)
console.log(`Source .blend dir: ${relative(sourceDir)}`)
console.log(`Model .glb dir:    ${relative(modelDir)}`)
console.log(`Mesh mode:         ${meshMode}`)

const results = []
for (const loadName of loadNames) {
  const blend = path.join(sourceDir, `${loadName}.blend`)
  const glb = path.join(modelDir, `${loadName}.glb`)
  const result = { loadName, blend: relative(blend), glb: relative(glb), generatedBlend: false, exportedGlb: false }
  console.log(`\n[${results.length + 1}/${loadNames.length}] ${loadName}`)

  if (args.exportOnly !== true) {
    if (fs.existsSync(blend) && args.forceSource !== true) {
      console.log(`  keep source: ${relative(blend)}`)
    } else {
      runNode('tools/generate-labware-template.mjs', [
        '--load-name', loadName,
        '--out', relative(blend),
        '--mesh-mode', meshMode,
        '--max-well-anchors', maxWellAnchors,
        ...(args.forceSource === true ? ['--force'] : []),
      ], args.dryRun)
      result.generatedBlend = true
    }
  }

  if (args.templatesOnly !== true) {
    if (!fs.existsSync(blend) && args.dryRun !== true) {
      throw new Error(`Cannot export missing Blender source for ${loadName}: ${blend}`)
    }
    runNode('tools/export-glb.mjs', [
      '--blend', relative(blend),
      '--out', relative(glb),
    ], args.dryRun)
    result.exportedGlb = true
  }

  results.push(result)
}

if (args.skipAnchors !== true && args.templatesOnly !== true) {
  runNode('tools/generate-anchor-catalog.mjs', [
    '--source-root', relative(path.dirname(modelDir)),
    '--out', 'assets/generated/asset-anchor-catalog.generated.json',
  ], args.dryRun)
}

const generated = results.filter(result => result.generatedBlend).length
const exported = results.filter(result => result.exportedGlb).length
console.log(`\nDone. ${generated} .blend source files generated, ${exported} GLB files exported.`)

function selectLoadNames(parsed) {
  if (parsed.only != null) return unique(parsed.only.split(',').map(item => item.trim()).filter(Boolean)).sort()
  if (parsed.allOfficial === true) return listOfficialLoadNames().sort()
  return readRegisteredLoadNames().sort()
}

function readRegisteredLoadNames() {
  const manifestPath = path.join(repoRoot, 'src', 'devices', 'flex', 'flexLabwareModelManifest.ts')
  const source = fs.readFileSync(manifestPath, 'utf8')
  const match = source.match(/FLEX_LABWARE_MODEL_LOAD_NAMES\s*=\s*\[([\s\S]*?)\]\s*as const/)
  if (match == null) fail('Could not find FLEX_LABWARE_MODEL_LOAD_NAMES in flexLabwareModelManifest.ts.')
  return unique(Array.from(match[1].matchAll(/'([^']+)'/g)).map(item => item[1]))
}

function listOfficialLoadNames() {
  const root = path.join(repoRoot, 'shared-data', 'labware', 'definitions', '2')
  if (!fs.existsSync(root)) fail(`Official labware definitions were not found: ${root}`)
  return unique(fs.readdirSync(root, { withFileTypes: true })
    .filter(entry => entry.isDirectory())
    .map(entry => entry.name))
}

function runNode(script, scriptArgs, dryRun) {
  const command = [process.execPath, script, ...scriptArgs]
  if (dryRun === true) {
    console.log(`  dry-run: ${command.map(quoteArg).join(' ')}`)
    return
  }
  const result = spawnSync(process.execPath, [script, ...scriptArgs], {
    cwd: repoRoot,
    stdio: 'inherit',
    encoding: 'utf8',
  })
  if (result.error != null) throw result.error
  if (result.status !== 0) throw new Error(`${script} failed with status ${result.status}.`)
}

function relative(file) {
  return path.relative(repoRoot, file).replace(/\\/g, '/')
}

function unique(values) {
  return Array.from(new Set(values))
}

function quoteArg(value) {
  return /\s/.test(value) ? JSON.stringify(value) : value
}

function parseArgs(argv) {
  const parsed = {}
  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index]
    if (arg === '--') continue
    if (arg === '--help' || arg === '-h') parsed.help = true
    else if (arg === '--all-official') parsed.allOfficial = true
    else if (arg === '--only') parsed.only = readValue(argv, ++index, arg)
    else if (arg === '--source-dir') parsed.sourceDir = readValue(argv, ++index, arg)
    else if (arg === '--model-dir') parsed.modelDir = readValue(argv, ++index, arg)
    else if (arg === '--mesh-mode') parsed.meshMode = readValue(argv, ++index, arg)
    else if (arg === '--max-well-anchors') parsed.maxWellAnchors = readValue(argv, ++index, arg)
    else if (arg === '--force-source') parsed.forceSource = true
    else if (arg === '--templates-only') parsed.templatesOnly = true
    else if (arg === '--export-only') parsed.exportOnly = true
    else if (arg === '--skip-anchors') parsed.skipAnchors = true
    else if (arg === '--dry-run') parsed.dryRun = true
    else fail(`Unknown argument: ${arg}`)
  }
  if (parsed.templatesOnly === true && parsed.exportOnly === true) fail('Use either --templates-only or --export-only, not both.')
  return parsed
}

function readValue(argv, index, flag) {
  const value = argv[index]
  if (value == null || value.startsWith('--')) fail(`Expected a value after ${flag}.`)
  return value
}

function printHelp() {
  console.log(`Generate official-data-driven labware Blender sources and GLB assets.

Defaults:
  - reads FLEX_LABWARE_MODEL_LOAD_NAMES from src/devices/flex/flexLabwareModelManifest.ts
  - creates missing .blend sources under assets/source/blender/labware
  - exports GLB files under assets/models/labware
  - uses mesh-mode draft for low-poly official-dimension bodies with semantic anchors

Usage:
  pnpm.CMD run labware:assets
  pnpm.CMD run labware:assets -- --only opentrons_flex_96_tiprack_200ul
  pnpm.CMD run labware:assets -- --all-official --templates-only

Options:
  --all-official             Generate for every shared-data labware definition loadName.
  --only <a,b,c>             Comma-separated loadNames to process.
  --source-dir <path>        Source .blend output directory. Default assets/source/blender/labware.
  --model-dir <path>         GLB output directory. Default assets/models/labware.
  --mesh-mode <mode>         reference or draft. Default draft.
  --max-well-anchors <n>     Maximum wells to anchor. Default 384.
  --force-source             Overwrite existing .blend source files. Use carefully.
  --templates-only           Generate .blend files only.
  --export-only              Export existing .blend files only.
  --skip-anchors             Do not regenerate the anchor catalog after export.
  --dry-run                  Print commands without running Blender.
`)
}

function fail(message) {
  console.error(message)
  process.exit(1)
}
