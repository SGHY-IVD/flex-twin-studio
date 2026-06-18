import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const auditScript = path.join(repoRoot, 'tools', 'audit-assets.mjs')
const assetRulesDoc = path.join(repoRoot, 'docs', 'ASSET_AUTHORING_AND_VALIDATION.md')

const defaultAudit = runAudit(['--json', '--quiet'])
assert.equal(defaultAudit.status, 0, defaultAudit.stderr)
const defaultReport = JSON.parse(defaultAudit.stdout)
assert.equal(defaultReport.errors.length, 0)
assert.ok(defaultReport.registeredAssets > 0)
assert.ok(defaultReport.registeredGlbs > 0)

const strictAudit = runAudit(['--strict', '--json', '--quiet'])
assert.notEqual(strictAudit.status, 0, 'strict audit should currently report known migration issues')
const strictReport = JSON.parse(strictAudit.stdout)
assert.ok(
  strictReport.errors.some((issue: { readonly kind: string; readonly message: string }) =>
    issue.kind === 'material' && issue.message.includes('material archetype slots')
  ),
  'strict audit should catch materials outside project archetype slots in current migrated assets'
)

const doc = fs.readFileSync(assetRulesDoc, 'utf8')
assert.match(doc, /Semantic Roots/)
assert.match(doc, /Material Names/)
assert.match(doc, /material-archetypes\/flex-material-archetypes\.json/)
assert.match(doc, /Validation Commands/)
assert.match(doc, /pnpm\.CMD run assets:audit/)
assert.match(doc, /pnpm\.CMD run assets:audit:strict/)

console.log('PASS asset audit tooling and documentation')

function runAudit(args: readonly string[]): { readonly status: number | null; readonly stdout: string; readonly stderr: string } {
  return spawnSync(process.execPath, [auditScript, ...args], {
    cwd: repoRoot,
    encoding: 'utf8',
  })
}
