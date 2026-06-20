import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')

const templateWrapper = path.join(repoRoot, 'tools', 'generate-labware-template.mjs')
const exportWrapper = path.join(repoRoot, 'tools', 'export-glb.mjs')
const migrationWrapper = path.join(repoRoot, 'tools', 'migrate-labware-anchors.mjs')
const templateScript = path.join(repoRoot, 'tools', 'blender', 'generate-labware-template.py')
const exportScript = path.join(repoRoot, 'tools', 'blender', 'export-glb.py')
const migrationScript = path.join(repoRoot, 'tools', 'blender', 'migrate-labware-anchors.py')

for (const file of [templateWrapper, exportWrapper, migrationWrapper, templateScript, exportScript, migrationScript]) {
  assert.equal(fs.existsSync(file), true, `Expected asset pipeline file to exist: ${file}`)
}

const packageJson = JSON.parse(fs.readFileSync(path.join(repoRoot, 'package.json'), 'utf8'))
assert.equal(packageJson.scripts['labware:template'], 'node tools/generate-labware-template.mjs')
assert.equal(packageJson.scripts['assets:export:glb'], 'node tools/export-glb.mjs')
assert.equal(packageJson.scripts['labware:anchors:migrate'], 'node tools/migrate-labware-anchors.mjs')

const templateHelp = spawnSync(process.execPath, [templateWrapper, '--help'], {
  cwd: repoRoot,
  encoding: 'utf8',
})
assert.equal(templateHelp.status, 0, templateHelp.stderr)
assert.match(templateHelp.stdout, /--load-name/)
assert.match(templateHelp.stdout, /--force/)
assert.match(templateHelp.stdout, /BLENDER_EXE/)

const templateWrapperSource = fs.readFileSync(templateWrapper, 'utf8')
assert.match(templateWrapperSource, /Refusing to overwrite existing Blender source asset/)
assert.match(templateWrapperSource, /--visual-model-key/)
assert.match(templateWrapperSource, /--visual-model-version/)

const exportHelp = spawnSync(process.execPath, [exportWrapper, '--help'], {
  cwd: repoRoot,
  encoding: 'utf8',
})
assert.equal(exportHelp.status, 0, exportHelp.stderr)
assert.match(exportHelp.stdout, /--blend/)
assert.match(exportHelp.stdout, /assets:export:glb/)

const exportWrapperSource = fs.readFileSync(exportWrapper, 'utf8')
assert.match(exportWrapperSource, /BLENDER_EXE/)
assert.match(exportWrapperSource, /--factory-startup/)
assert.match(exportWrapperSource, /tools', 'blender', 'export-glb.py/)

const templateSource = fs.readFileSync(templateScript, 'utf8')
assert.match(templateSource, /--material-archetypes/)
assert.match(templateSource, /MAT_LABWARE_BODY_REFERENCE/)
assert.match(templateSource, /fdt_material_archetype/)
assert.match(templateSource, /fdt_template_version/)
assert.match(templateSource, /fdt_anchor_schema_version/)
assert.match(templateSource, /GRIP_NEG_Y_FACE_ANCHOR/)
assert.match(templateSource, /fdt_authoring_status/)
assert.match(templateSource, /fdt_visual_model_key/)
assert.match(templateSource, /fdt_official_definition_key/)
assert.match(templateSource, /WELL_ANCHORS/)
assert.match(templateSource, /fdt_load_name/)

const migrationSource = fs.readFileSync(migrationScript, 'utf8')
assert.match(migrationSource, /EXPORT mesh fingerprints changed/)
assert.match(migrationSource, /MANAGED_HELPER_GROUPS/)

const exportSource = fs.readFileSync(exportScript, 'utf8')
assert.match(exportSource, /export_extras/)
assert.match(exportSource, /export_scene\.gltf/)

console.log('PASS blender asset pipeline wrappers and scripts')
