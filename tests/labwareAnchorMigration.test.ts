import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const migrationWrapper = path.join(repoRoot, 'tools', 'migrate-labware-anchors.mjs')
const migrationScript = path.join(repoRoot, 'tools', 'blender', 'migrate-labware-anchors.py')
const templateScript = path.join(repoRoot, 'tools', 'blender', 'generate-labware-template.py')
const validatorScript = path.join(repoRoot, 'tools', 'validate-anchor-catalog.mjs')

for (const file of [migrationWrapper, migrationScript, templateScript, validatorScript]) {
  assert.equal(fs.existsSync(file), true, `Expected labware anchor migration file to exist: ${file}`)
}

const packageJson = JSON.parse(fs.readFileSync(path.join(repoRoot, 'package.json'), 'utf8'))
assert.equal(packageJson.scripts['labware:anchors:migrate'], 'node tools/migrate-labware-anchors.mjs')

const help = spawnSync(process.execPath, [migrationWrapper, '--help'], { cwd: repoRoot, encoding: 'utf8' })
assert.equal(help.status, 0, help.stderr)
assert.match(help.stdout, /Migrate generated labware semantic anchors/)
assert.match(help.stdout, /preserves EXPORT meshes and materials/)
assert.match(help.stdout, /--anchor-schema-version/)
assert.match(help.stdout, /--dry-run/)

const dryRun = spawnSync(process.execPath, [migrationWrapper, '--only', 'opentrons_flex_96_tiprack_200ul', '--dry-run'], {
  cwd: repoRoot,
  encoding: 'utf8',
})
assert.equal(dryRun.status, 0, dryRun.stderr)
assert.match(dryRun.stdout, /Labware anchor migration: 1 loadNames/)
assert.match(dryRun.stdout, /opentrons_flex_96_tiprack_200ul\.blend/)
assert.match(dryRun.stdout, /migrate-labware-anchors\.py/)
assert.match(dryRun.stdout, /--definition/)
assert.match(dryRun.stdout, /--anchor-schema-version 2/)

const migrationSource = fs.readFileSync(migrationScript, 'utf8')
assert.match(migrationSource, /MANAGED_HELPER_GROUPS/)
assert.match(migrationSource, /HELPERS/)
assert.match(migrationSource, /EXPORT mesh fingerprints changed/)
assert.match(migrationSource, /len\(obj\.data\.vertices\)/)
assert.match(migrationSource, /len\(obj\.data\.polygons\)/)
assert.doesNotMatch(migrationSource, /reset_scene\(/)
assert.doesNotMatch(migrationSource, /bpy\.ops\.object\.delete\(\)/)

const templateSource = fs.readFileSync(templateScript, 'utf8')
assert.match(templateSource, /GRIP_NEG_Y_FACE_ANCHOR/)
assert.match(templateSource, /GRIP_POS_Y_FACE_ANCHOR/)
assert.match(templateSource, /fdt_grip_face_axis/)
assert.match(templateSource, /official_derived_helper/)
assert.doesNotMatch(templateSource, /GRIP_NEG_X_FACE_ANCHOR/)
assert.doesNotMatch(templateSource, /GRIP_POS_X_FACE_ANCHOR/)

const validatorSource = fs.readFileSync(validatorScript, 'utf8')
assert.match(validatorSource, /GRIP_NEG_X_FACE_ANCHOR/)
assert.match(validatorSource, /legacy X-face gripper anchor/)
assert.match(validatorSource, /GRIP_NEG_Y_FACE_ANCHOR/)
assert.match(validatorSource, /GRIP_POS_Y_FACE_ANCHOR/)

console.log('PASS labware anchor migration tooling')
