import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const auditScript = path.join(repoRoot, 'tools', 'audit-schemas.mjs')
const schemasRoot = path.join(repoRoot, 'schemas')
const strategyDoc = path.join(repoRoot, 'docs', 'SCHEMA_DRIVEN_STRATEGY.md')

const result = spawnSync(process.execPath, [auditScript, '--json', '--quiet'], {
  cwd: repoRoot,
  encoding: 'utf8',
})
assert.equal(result.status, 0, result.stderr)
const report = JSON.parse(result.stdout)
assert.equal(report.errors.length, 0)
assert.ok(report.schemaFiles >= 5)

const expectedSchemas = [
  'asset-manifest.schema.json',
  'material-catalog.schema.json',
  'material-archetypes.schema.json',
  'interaction-surface.schema.json',
  'device-package.schema.json',
  'action-sequence.schema.json',
]
expectedSchemas.forEach(fileName => {
  const file = path.join(schemasRoot, fileName)
  assert.equal(fs.existsSync(file), true, `${fileName} should exist`)
  const schema = JSON.parse(fs.readFileSync(file, 'utf8'))
  assert.equal(schema.$schema, 'https://json-schema.org/draft/2020-12/schema')
  assert.equal(schema.$id.endsWith(`/schemas/${fileName}`), true)
  assert.equal(schema.properties.schemaVersion.const, 1)
})

const doc = fs.readFileSync(strategyDoc, 'utf8')
assert.match(doc, /JSON Schema -> JSON data -> validator -> adapter\/normalizer -> TypeScript runtime model/)
assert.match(doc, /pnpm\.CMD run schemas:audit/)
assert.match(doc, /Official Opentrons data keeps official Opentrons schemas/)

console.log('PASS schema-driven strategy and schema audit')
