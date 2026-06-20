import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const batchScript = path.join(repoRoot, 'tools', 'generate-labware-assets.mjs')
const templateScript = path.join(repoRoot, 'tools', 'generate-labware-template.mjs')
const exportScript = path.join(repoRoot, 'tools', 'export-glb.mjs')

for (const file of [batchScript, templateScript, exportScript]) {
  assert.equal(fs.existsSync(file), true, `Expected labware asset pipeline file: ${file}`)
}

const packageJson = JSON.parse(fs.readFileSync(path.join(repoRoot, 'package.json'), 'utf8'))
assert.equal(packageJson.scripts['labware:assets'], 'node tools/generate-labware-assets.mjs')

const help = spawnSync(process.execPath, [batchScript, '--help'], { cwd: repoRoot, encoding: 'utf8' })
assert.equal(help.status, 0, help.stderr)
assert.match(help.stdout, /Generate official-data-driven labware Blender sources and GLB assets/)
assert.match(help.stdout, /--all-official/)
assert.match(help.stdout, /--force-source/)
assert.match(help.stdout, /--dry-run/)

const dryRun = spawnSync(process.execPath, [batchScript, '--only', 'opentrons_flex_96_tiprack_200ul', '--dry-run', '--skip-anchors'], {
  cwd: repoRoot,
  encoding: 'utf8',
})
assert.equal(dryRun.status, 0, dryRun.stderr)
assert.match(dryRun.stdout, /Labware asset batch: 1 loadNames/)
assert.match(dryRun.stdout, /keep source|tools\/generate-labware-template\.mjs/)
assert.match(dryRun.stdout, /tools\/export-glb\.mjs/)
assert.match(dryRun.stdout, /assets\/source\/blender\/labware\/opentrons_flex_96_tiprack_200ul\.blend/)
assert.match(dryRun.stdout, /assets\/models\/labware\/opentrons_flex_96_tiprack_200ul\.glb/)

const forceDryRun = spawnSync(process.execPath, [batchScript, '--only', 'opentrons_flex_96_tiprack_200ul', '--dry-run', '--skip-anchors', '--force-source'], {
  cwd: repoRoot,
  encoding: 'utf8',
})
assert.equal(forceDryRun.status, 0, forceDryRun.stderr)
assert.match(forceDryRun.stdout, /tools\/generate-labware-template\.mjs/)
assert.match(forceDryRun.stdout, /--mesh-mode draft/)

const batchSource = fs.readFileSync(batchScript, 'utf8')
assert.match(batchSource, /FLEX_LABWARE_MODEL_LOAD_NAMES/)
assert.match(batchSource, /fs\.existsSync\(blend\) && args\.forceSource !== true/)
assert.match(batchSource, /assets\/source\/blender\/labware/)
assert.match(batchSource, /assets\/models\/labware/)

console.log('PASS labware batch asset generation script')
