#!/usr/bin/env node
import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const defaultBlenderExe = path.join('D:\\', '\u5efa\u6a21\u8f6f\u4ef6', 'blender', 'blender.exe')
const args = parseArgs(process.argv.slice(2))

if (args.help) {
  printHelp()
  process.exit(0)
}

const blenderExe = process.env.BLENDER_EXE ?? defaultBlenderExe
if (!fs.existsSync(blenderExe) && args.dryRun !== true) {
  fail(`Blender executable was not found: ${blenderExe}
Set BLENDER_EXE to your blender.exe path, then rerun the command.`)
}

const loadNames = selectLoadNames(args)
if (loadNames.length === 0) fail('No labware load names were selected.')

const sourceDir = path.resolve(repoRoot, args.sourceDir ?? 'assets/source/blender/labware')
const maxWellAnchors = args.maxWellAnchors ?? '384'
const anchorSchemaVersion = args.anchorSchemaVersion ?? '2'
const blenderScript = path.join(repoRoot, 'tools', 'blender', 'migrate-labware-anchors.py')

console.log(`Labware anchor migration: ${loadNames.length} loadNames`)
console.log(`Source .blend dir:       ${relative(sourceDir)}`)
console.log(`Anchor schema version:   ${anchorSchemaVersion}`)

const results = []
for (const loadName of loadNames) {
  const blend = path.join(sourceDir, `${loadName}.blend`)
  const definition = findDefinitionByLoadName(loadName, args.version)
  const result = { loadName, blend: relative(blend), definition: definition == null ? null : relative(definition), migrated: false }
  console.log(`\n[${results.length + 1}/${loadNames.length}] ${loadName}`)

  if (definition == null) fail(`Could not find an official labware definition for ${loadName}.`)
  if (!fs.existsSync(blend)) fail(`Cannot migrate missing Blender source for ${loadName}: ${blend}`)

  runBlender(blend, definition, maxWellAnchors, anchorSchemaVersion, args.dryRun)
  result.migrated = args.dryRun !== true
  results.push(result)
}

const migrated = results.filter(result => result.migrated).length
console.log(`\nDone. ${migrated} .blend source files migrated.`)

function runBlender(blend, definition, maxWellAnchors, anchorSchemaVersion, dryRun) {
  const blenderArgs = [
    '--background',
    '--factory-startup',
    blend,
    '--python',
    blenderScript,
    '--',
    '--definition',
    definition,
    '--max-well-anchors',
    maxWellAnchors,
    '--anchor-schema-version',
    anchorSchemaVersion,
  ]

  if (dryRun === true) {
    console.log(`  dry-run: ${quoteArg(blenderExe)} ${blenderArgs.map(quoteArg).join(' ')}`)
    return
  }

  const result = spawnSync(blenderExe, blenderArgs, {
    cwd: repoRoot,
    stdio: 'inherit',
    encoding: 'utf8',
  })
  if (result.error != null) throw result.error
  if (result.status !== 0) throw new Error(`Blender migration failed with status ${result.status}.`)
}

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

function findDefinitionByLoadName(loadName, requestedVersion) {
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
    else if (arg === '--version') parsed.version = readValue(argv, ++index, arg)
    else if (arg === '--max-well-anchors') parsed.maxWellAnchors = readValue(argv, ++index, arg)
    else if (arg === '--anchor-schema-version') parsed.anchorSchemaVersion = readValue(argv, ++index, arg)
    else if (arg === '--dry-run') parsed.dryRun = true
    else fail(`Unknown argument: ${arg}`)
  }
  return parsed
}

function readValue(argv, index, flag) {
  const value = argv[index]
  if (value == null || value.startsWith('--')) fail(`Expected a value after ${flag}.`)
  return value
}

function printHelp() {
  console.log(`Migrate generated labware semantic anchors in existing Blender source files.

This command preserves EXPORT meshes and materials. It only rebuilds generated HELPERS anchor groups
from official Opentrons labware definitions.

Usage:
  pnpm.CMD run labware:anchors:migrate
  pnpm.CMD run labware:anchors:migrate -- --only opentrons_flex_96_tiprack_200ul
  pnpm.CMD run labware:anchors:migrate -- --dry-run

Options:
  --all-official                Migrate every shared-data labware definition loadName.
  --only <a,b,c>                Comma-separated loadNames to process.
  --source-dir <path>           Source .blend directory. Default assets/source/blender/labware.
  --version <version>           Optional official definition version filter.
  --max-well-anchors <count>    Maximum wells to anchor. Default 384.
  --anchor-schema-version <n>   Semantic anchor schema version to stamp. Default 2.
  --dry-run                     Print Blender commands without opening files.

Blender:
  Uses BLENDER_EXE if set, otherwise ${defaultBlenderExe}`)
}

function fail(message) {
  console.error(message)
  process.exit(1)
}