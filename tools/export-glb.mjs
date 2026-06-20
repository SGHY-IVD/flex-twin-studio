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

if (args.blend == null) fail('Expected --blend <path>.')
if (args.out == null) fail('Expected --out <path>.')

const blenderExe = process.env.BLENDER_EXE ?? defaultBlenderExe
if (!fs.existsSync(blenderExe)) {
  fail(`Blender executable was not found: ${blenderExe}
Set BLENDER_EXE to your blender.exe path, then rerun the command.`)
}

const blendPath = path.resolve(repoRoot, args.blend)
if (!fs.existsSync(blendPath)) fail(`Blend file does not exist: ${blendPath}`)

const output = path.resolve(repoRoot, args.out)
const script = path.join(repoRoot, 'tools', 'blender', 'export-glb.py')
const blenderArgs = [
  '--background',
  '--factory-startup',
  blendPath,
  '--python',
  script,
  '--',
  '--out',
  output,
]

const result = spawnSync(blenderExe, blenderArgs, {
  cwd: repoRoot,
  encoding: 'utf8',
  stdio: 'inherit',
})

if (result.error != null) fail(`Failed to launch Blender: ${result.error.message}`)
if (result.status !== 0) fail(`Blender exited with status ${result.status}.`)

function parseArgs(argv) {
  const parsed = {}
  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index]
    if (arg === '--') continue
    if (arg === '--help' || arg === '-h') parsed.help = true
    else if (arg === '--blend') parsed.blend = readValue(argv, ++index, arg)
    else if (arg === '--out') parsed.out = readValue(argv, ++index, arg)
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
  console.log(`Export a Blender source file to GLB with FLEX Twin Studio defaults.

Usage:
  pnpm.CMD run assets:export:glb -- --blend assets/source/blender/labware/opentrons_flex_96_tiprack_200ul.blend --out assets/models/labware/opentrons_flex_96_tiprack_200ul.glb

Blender:
  Uses BLENDER_EXE if set, otherwise ${defaultBlenderExe}`)
}

function fail(message) {
  console.error(message)
  process.exit(1)
}

