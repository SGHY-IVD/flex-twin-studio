import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const materialContractPath = path.join(repoRoot, 'src', 'kernel', 'contracts', 'material.ts')
const materialContract = fs.readFileSync(materialContractPath, 'utf8')

assert.equal(
  /from ['"](?:three|.*runtime\/three|.*runtime\\three)['"]/.test(materialContract),
  false,
  'material contract must stay renderer-neutral and must not import Three.js runtime code'
)

assert.match(materialContract, /export interface MaterialAppearance/)
assert.match(materialContract, /export interface MaterialToken/)
assert.match(materialContract, /export interface MaterialCatalog/)
assert.match(materialContract, /export interface MaterialOverride/)

console.log('PASS material contract boundary scan')
