import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
type AnchorCatalog = {
  readonly assets: readonly AnchorAsset[]
}

type AnchorAsset = {
  readonly uri: string
  readonly profile: string
  readonly assetMetadata: Record<string, unknown>
  readonly anchorGroups: readonly AnchorGroup[]
  readonly anchors: readonly Anchor[]
  readonly summary: {
    readonly explicitPositionCount: number
    readonly generatedFromOfficialData: boolean
  }
}

type AnchorGroup = { readonly name: string }

type Anchor = {
  readonly nodeName: string
  readonly wellPoint?: string
  readonly position: { readonly x: number; readonly y: number; readonly z: number }
}

const catalogScript = path.join(repoRoot, 'tools', 'generate-anchor-catalog.mjs')
const auditScript = path.join(repoRoot, 'tools', 'validate-anchor-catalog.mjs')
const schemaPath = path.join(repoRoot, 'schemas', 'asset-anchor-catalog.schema.json')
const modelsRoot = path.join(repoRoot, 'assets', 'models')

for (const file of [catalogScript, auditScript, schemaPath]) {
  assert.equal(fs.existsSync(file), true, `Expected anchor catalog file to exist: ${file}`)
}

const packageJson = JSON.parse(fs.readFileSync(path.join(repoRoot, 'package.json'), 'utf8'))
assert.equal(packageJson.scripts['assets:anchors'], 'node tools/generate-anchor-catalog.mjs')
assert.equal(packageJson.scripts['assets:anchors:models'], 'node tools/generate-anchor-catalog.mjs --source-root assets/models --out assets/generated/asset-anchor-catalog.generated.json')
assert.equal(packageJson.scripts['assets:anchors:audit'], 'node tools/validate-anchor-catalog.mjs')

const schema = JSON.parse(fs.readFileSync(schemaPath, 'utf8'))
assert.equal(schema.properties.schemaVersion.const, 1)
assert.ok(schema.$defs.anchorGroup)
assert.ok(schema.$defs.anchorSummary)
assert.ok(schema.$defs.assetAnchors.required.includes('assetMetadata'))
assert.ok(schema.$defs.assetAnchors.required.includes('anchorGroups'))
assert.ok(schema.$defs.assetAnchors.required.includes('summary'))

const catalogHelp = spawnSync(process.execPath, [catalogScript, '--help'], { cwd: repoRoot, encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 })
assert.equal(catalogHelp.status, 0, catalogHelp.stderr)
assert.match(catalogHelp.stdout, /Generate a GLB semantic anchor catalog/)
assert.match(catalogHelp.stdout, /--source-root/)

const auditHelp = spawnSync(process.execPath, [auditScript, '--help'], { cwd: repoRoot, encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 })
assert.equal(auditHelp.status, 0, auditHelp.stderr)
assert.match(auditHelp.stdout, /Validate generated semantic anchor catalog data/)
assert.match(auditHelp.stdout, /--strict/)

if (fs.existsSync(modelsRoot)) {
  const catalogResult = spawnSync(process.execPath, [catalogScript, '--source-root', 'assets/models', '--json'], {
    cwd: repoRoot,
    encoding: 'utf8',
    maxBuffer: 64 * 1024 * 1024,
  })
  assert.equal(catalogResult.status, 0, catalogResult.stderr)
  const catalog = JSON.parse(catalogResult.stdout) as AnchorCatalog
  assert.ok(catalog.assets.length >= 1)
  assert.ok(catalog.assets.some(asset => asset.assetMetadata.fdt_source === 'opentrons_shared_data'))

  const labware = catalog.assets.find(asset => asset.assetMetadata.fdt_asset_kind === 'official_labware_template')
  assert.ok(labware, 'Expected at least one official labware template in model assets')
  assert.equal(labware.profile, 'labware')
  assert.ok(labware.anchorGroups.some(group => group.name === 'FRAME_ANCHORS'))
  assert.ok(labware.anchorGroups.some(group => group.name === 'WELL_ANCHORS'))
  assert.ok(labware.anchorGroups.some(group => group.name === 'STACK_ANCHORS'))
  assert.ok(labware.anchorGroups.some(group => group.name === 'GRIPPER_ANCHORS'))
  assert.ok(labware.anchors.some(anchor => anchor.nodeName === 'WELL_A1_ANCHOR' && anchor.wellPoint === 'bottom'))
  assert.ok(labware.anchors.some(anchor => anchor.nodeName === 'WELL_A1_CENTER_ANCHOR' && anchor.wellPoint === 'center'))
  assert.ok(labware.anchors.some(anchor => anchor.nodeName === 'WELL_A1_TOP_ANCHOR' && anchor.wellPoint === 'top'))

  const gripperPreview = catalog.assets.find(asset => asset.uri.endsWith('opentrons_flex_96_tiprack_200ul.glb'))
  assert.ok(gripperPreview, 'Expected gripper-compatible model labware asset')
  assert.ok(!gripperPreview.anchors.some(anchor => anchor.nodeName === 'GRIP_NEG_X_FACE_ANCHOR' || anchor.nodeName === 'GRIP_POS_X_FACE_ANCHOR'))
  const gripCenter = gripperPreview.anchors.find(anchor => anchor.nodeName === 'GRIP_CENTER_ANCHOR')
  const gripNegativeY = gripperPreview.anchors.find(anchor => anchor.nodeName === 'GRIP_NEG_Y_FACE_ANCHOR')
  const gripPositiveY = gripperPreview.anchors.find(anchor => anchor.nodeName === 'GRIP_POS_Y_FACE_ANCHOR')
  assert.ok(gripCenter, 'Expected grip center anchor')
  assert.ok(gripNegativeY, 'Expected negative local Y grip face anchor')
  assert.ok(gripPositiveY, 'Expected positive local Y grip face anchor')
  assert.equal(gripNegativeY.position.y, 0)
  assert.equal(gripNegativeY.position.x, gripCenter.position.x)
  assert.equal(gripPositiveY.position.x, gripCenter.position.x)
  assert.equal(gripNegativeY.position.z, gripCenter.position.z)
  assert.equal(gripPositiveY.position.z, gripCenter.position.z)
  assert.ok(gripPositiveY.position.y > gripCenter.position.y)

  assert.ok(labware.summary.explicitPositionCount > 0)
  assert.equal(labware.summary.generatedFromOfficialData, true)

  const auditResult = spawnSync(process.execPath, [auditScript, '--source-root', 'assets/models', '--json'], {
    cwd: repoRoot,
    encoding: 'utf8',
    maxBuffer: 64 * 1024 * 1024,
  })
  assert.equal(auditResult.status, 0, auditResult.stderr)
  const audit = JSON.parse(auditResult.stdout)
  assert.equal(audit.errors.length, 0)
  assert.ok(audit.officialAssets >= 1)
}

console.log('PASS asset anchor catalog tooling')
