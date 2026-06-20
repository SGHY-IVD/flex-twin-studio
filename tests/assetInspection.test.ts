import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const inspectScript = path.join(repoRoot, 'tools', 'inspect-assets.mjs')
const generatedPath = path.join(repoRoot, 'assets', 'generated', 'asset-inspection.generated.json')
const generatedBeforeTest = fs.existsSync(generatedPath) ? fs.readFileSync(generatedPath, 'utf8') : undefined

const inspection = runInspect(['--json', '--quiet'])
assert.equal(inspection.status, 0, inspection.stderr)

const report = JSON.parse(inspection.stdout) as AssetInspectionReport
assert.equal(report.schemaVersion, 1)
assert.equal(report.generatedBy, 'tools/inspect-assets.mjs')
assert.equal(report.sourceRoot, 'assets/models')
assert.equal(report.generatedPath, 'assets/generated/asset-inspection.generated.json')
assert.ok(report.assetCount > 0)
assert.ok(report.assets.some(asset => asset.profile === 'robot'), 'inspection should include at least one robot GLB')
assert.ok(report.assets.some(asset => asset.profile === 'tool'), 'inspection should include at least one tool GLB')
assert.ok(report.assets.some(asset => asset.profile === 'deck'), 'inspection should include at least one deck GLB')
assert.ok(report.assets.some(asset => asset.profile === 'labware'), 'inspection should include at least one labware GLB')
assert.ok(report.assets.every(asset => asset.uri.startsWith('models/') && asset.uri.endsWith('.glb')))
assert.ok(report.assets.every(asset => Array.isArray(asset.rootCandidates)))
assert.ok(report.assets.every(asset => Array.isArray(asset.nodes)))
assert.ok(report.assets.every(asset => Array.isArray(asset.meshes)))
assert.ok(report.assets.every(asset => Array.isArray(asset.materials)))
assert.ok(report.assets.every(asset => Array.isArray(asset.animations)))
assert.ok(report.assets.every(asset => typeof asset.detectedStatus.readable === 'boolean'))

try {
  const write = runInspect(['--write', '--quiet'])
  assert.equal(write.status, 0, write.stderr)
  assert.ok(fs.existsSync(generatedPath), 'asset inspection --write should create the generated inspection file')

  const generated = JSON.parse(fs.readFileSync(generatedPath, 'utf8')) as AssetInspectionReport
  assert.equal(generated.generatedPath, 'assets/generated/asset-inspection.generated.json')
  assert.equal(generated.assetCount, report.assetCount)
  assert.ok(generated.assets.some(asset => asset.profile === 'robot'))
  assert.ok(generated.assets.some(asset => asset.profile === 'tool'))
  assert.ok(generated.assets.some(asset => asset.profile === 'deck'))
  assert.ok(generated.assets.some(asset => asset.profile === 'labware'))
} finally {
  if (generatedBeforeTest == null) fs.rmSync(generatedPath, { force: true })
  else fs.writeFileSync(generatedPath, generatedBeforeTest)
}

console.log('PASS asset inspection tooling')

function runInspect(args: readonly string[]): { readonly status: number | null; readonly stdout: string; readonly stderr: string } {
  return spawnSync(process.execPath, [inspectScript, ...args], {
    cwd: repoRoot,
    encoding: 'utf8',
    maxBuffer: 64 * 1024 * 1024,
  })
}

interface AssetInspectionReport {
  readonly schemaVersion: 1
  readonly generatedBy: string
  readonly generatedAt: string
  readonly sourceRoot: string
  readonly generatedPath: string
  readonly assetCount: number
  readonly profileCounts: Readonly<Record<string, number>>
  readonly errors: readonly unknown[]
  readonly warnings: readonly unknown[]
  readonly assets: readonly AssetInspection[]
}

interface AssetInspection {
  readonly uri: string
  readonly profile: string
  readonly rootCandidates: readonly unknown[]
  readonly nodes: readonly unknown[]
  readonly meshes: readonly unknown[]
  readonly materials: readonly unknown[]
  readonly animations: readonly unknown[]
  readonly detectedStatus: {
    readonly readable: boolean
    readonly status: string
    readonly warnings: readonly string[]
    readonly errors: readonly string[]
  }
}
