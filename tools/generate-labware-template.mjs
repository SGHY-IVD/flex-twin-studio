#!/usr/bin/env node
import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const defaultBlenderExe = path.join('D:\\', '\u5efa\u6a21\u8f6f\u4ef6', 'blender', 'blender.exe')
const templateVersion = '1'
const visualModelVersion = '1'
const args = parseArgs(process.argv.slice(2))

if (args.help) {
  printHelp()
  process.exit(0)
}

const blenderExe = process.env.BLENDER_EXE ?? defaultBlenderExe
if (!fs.existsSync(blenderExe)) {
  fail(`Blender executable was not found: ${blenderExe}
Set BLENDER_EXE to your blender.exe path, then rerun the command.`)
}

const definition = args.definition == null
  ? findDefinitionByLoadName(args.loadName, args.version)
  : path.resolve(repoRoot, args.definition)

if (definition == null) {
  fail(`Could not find a labware definition for loadName '${args.loadName}'.`)
}
if (!fs.existsSync(definition)) {
  fail(`Labware definition does not exist: ${definition}`)
}

const loadName = args.loadName ?? readLoadName(definition)
const output = path.resolve(repoRoot, args.out ?? `assets/source/blender/labware/${loadName}.blend`)
const script = path.join(repoRoot, 'tools', 'blender', 'generate-labware-template.py')
const maxWellAnchors = args.maxWellAnchors ?? '384'
const meshMode = args.meshMode ?? 'reference'

if (fs.existsSync(output) && args.force !== true) {
  fail(`Refusing to overwrite existing Blender source asset: ${output}
Use --force only for disposable/generated templates. Hand-authored .blend files should be migrated, not regenerated.`)
}

const blenderArgs = [
  '--background',
  '--factory-startup',
  '--python',
  script,
  '--',
  '--definition',
  definition,
  '--out',
  output,
  '--max-well-anchors',
  maxWellAnchors,
  '--mesh-mode',
  meshMode,
  '--material-archetypes',
  path.join(repoRoot, 'assets', 'material-archetypes', 'flex-material-archetypes.json'),
  '--template-version',
  templateVersion,
  '--visual-model-key',
  loadName,
  '--visual-model-version',
  visualModelVersion,
]

const result = spawnSync(blenderExe, blenderArgs, {
  cwd: repoRoot,
  encoding: 'utf8',
  stdio: 'inherit',
})

if (result.error != null) {
  fail(`Failed to launch Blender: ${result.error.message}`)
}
if (result.status !== 0) {
  fail(`Blender exited with status ${result.status}.`)
}

function parseArgs(argv) {
  const parsed = {}
  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index]
    if (arg === '--') continue
    if (arg === '--help' || arg === '-h') parsed.help = true
    else if (arg === '--load-name') parsed.loadName = readValue(argv, ++index, arg)
    else if (arg === '--definition') parsed.definition = readValue(argv, ++index, arg)
    else if (arg === '--out') parsed.out = readValue(argv, ++index, arg)
    else if (arg === '--version') parsed.version = readValue(argv, ++index, arg)
    else if (arg === '--max-well-anchors') parsed.maxWellAnchors = readValue(argv, ++index, arg)
    else if (arg === '--mesh-mode') parsed.meshMode = readValue(argv, ++index, arg)
    else if (arg === '--force') parsed.force = true
    else fail(`Unknown argument: ${arg}`)
  }
  if (!parsed.help && parsed.loadName == null && parsed.definition == null) {
    fail('Expected --load-name or --definition.')
  }
  return parsed
}

function readValue(argv, index, flag) {
  const value = argv[index]
  if (value == null || value.startsWith('--')) fail(`Expected a value after ${flag}.`)
  return value
}

function findDefinitionByLoadName(loadName, requestedVersion) {
  if (loadName == null) return null
  const root = path.join(repoRoot, 'shared-data', 'labware', 'definitions')
  const matches = listJsonFiles(root)
    .map(file => ({ file, definition: safeReadJson(file) }))
    .filter(entry => entry.definition?.parameters?.loadName === loadName)
    .filter(entry => requestedVersion == null || String(entry.definition.version) === String(requestedVersion))
    .sort((a, b) => {
      const schemaDelta = Number(b.definition.schemaVersion ?? 0) - Number(a.definition.schemaVersion ?? 0)
      if (schemaDelta !== 0) return schemaDelta
      return Number(b.definition.version ?? 0) - Number(a.definition.version ?? 0)
    })
  return matches[0]?.file ?? null
}

function listJsonFiles(directory) {
  if (!fs.existsSync(directory)) return []
  return fs.readdirSync(directory, { withFileTypes: true }).flatMap(entry => {
    const full = path.join(directory, entry.name)
    if (entry.isDirectory()) return listJsonFiles(full)
    return entry.isFile() && entry.name.endsWith('.json') ? [full] : []
  })
}

function safeReadJson(file) {
  try {
    return JSON.parse(fs.readFileSync(file, 'utf8'))
  } catch {
    return null
  }
}

function readLoadName(file) {
  const loadName = safeReadJson(file)?.parameters?.loadName
  if (typeof loadName !== 'string' || loadName === '') {
    fail(`Definition is missing parameters.loadName: ${file}`)
  }
  return loadName
}

function printHelp() {
  console.log(`Generate a Blender labware source template from official Opentrons shared-data.

Usage:
  pnpm.CMD run labware:template -- --load-name opentrons_flex_96_tiprack_200ul
  pnpm.CMD run labware:template -- --definition shared-data/labware/definitions/2/opentrons_flex_96_tiprack_200ul/1.json --out assets/source/blender/labware/opentrons_flex_96_tiprack_200ul.blend

Options:
  --load-name <name>          Official labware loadName to locate locally.
  --definition <path>         Explicit official definition JSON path.
  --version <version>         Optional official definition version filter.
  --out <path>                Output .blend path. Defaults under assets/source/blender/labware.
  --max-well-anchors <count>  Maximum wells to create semantic anchors for. Each well gets bottom, center, and top anchors. Default: 384.
  --mesh-mode <mode>          reference or draft. Draft creates a generated low-poly body with official well cutouts.
  --force                     Overwrite an existing .blend. Use only for disposable templates.

Blender:
  Uses BLENDER_EXE if set, otherwise ${defaultBlenderExe}`)
}

function fail(message) {
  console.error(message)
  process.exit(1)
}
