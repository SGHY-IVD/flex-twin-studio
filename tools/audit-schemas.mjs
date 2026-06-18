#!/usr/bin/env node
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const schemasRoot = path.join(repoRoot, 'schemas')
const args = new Set(process.argv.slice(2))
const json = args.has('--json')
const quiet = args.has('--quiet')
const draft = 'https://json-schema.org/draft/2020-12/schema'
const idPrefix = 'https://flex-twin-studio.local/schemas/'

const report = auditSchemas()
if (json) console.log(JSON.stringify(report, null, 2))
else print(report)
process.exitCode = report.errors.length === 0 ? 0 : 1

function auditSchemas() {
  const errors = []
  const warnings = []
  const files = fs.existsSync(schemasRoot)
    ? listFiles(schemasRoot).filter(file => file.endsWith('.schema.json')).sort()
    : []
  const ids = new Map()

  if (files.length === 0) errors.push(issue('<schemas>', 'schema', 'No .schema.json files found.'))

  for (const file of files) {
    const relative = path.relative(repoRoot, file).replace(/\\/g, '/')
    let schema
    try { schema = JSON.parse(fs.readFileSync(file, 'utf8')) }
    catch (error) {
      errors.push(issue(relative, 'json', error instanceof Error ? error.message : String(error)))
      continue
    }

    validateTopLevel(relative, schema, errors, warnings)
    if (typeof schema.$id === 'string') {
      if (ids.has(schema.$id)) errors.push(issue(relative, 'id', `Duplicate $id also used by ${ids.get(schema.$id)}.`))
      ids.set(schema.$id, relative)
    }
    validateRefs(relative, schema, errors)
  }

  return { schemaFiles: files.length, errors, warnings }
}

function validateTopLevel(file, schema, errors, warnings) {
  if (schema.$schema !== draft) errors.push(issue(file, 'draft', `$schema must be ${draft}.`))
  if (typeof schema.$id !== 'string' || !schema.$id.startsWith(idPrefix)) errors.push(issue(file, 'id', `$id must start with ${idPrefix}.`))
  if (typeof schema.$id === 'string' && !schema.$id.endsWith(path.basename(file))) errors.push(issue(file, 'id', `$id should end with ${path.basename(file)}.`))
  if (typeof schema.title !== 'string' || schema.title.length === 0) errors.push(issue(file, 'title', 'Schema title is required.'))
  if (schema.type !== 'object') warnings.push(issue(file, 'type', 'Top-level schema type should normally be object.'))
  if (schema.additionalProperties !== false) warnings.push(issue(file, 'strictness', 'Top-level additionalProperties should normally be false.'))
  if (!Array.isArray(schema.required) || !schema.required.includes('schemaVersion')) errors.push(issue(file, 'version', 'Top-level required must include schemaVersion.'))
  if (schema.properties?.schemaVersion?.const !== 1) errors.push(issue(file, 'version', 'properties.schemaVersion.const must be 1.'))
}

function validateRefs(file, schema, errors) {
  const refs = []
  walk(schema, value => {
    if (value && typeof value === 'object' && typeof value.$ref === 'string') refs.push(value.$ref)
  })
  refs.forEach(ref => {
    if (!ref.startsWith('#/')) return errors.push(issue(file, 'ref', `Only local #/ refs are allowed: ${ref}`))
    if (resolvePointer(schema, ref.slice(1)) === undefined) errors.push(issue(file, 'ref', `Unresolved local ref: ${ref}`))
  })
}

function resolvePointer(root, pointer) {
  return pointer.split('/').slice(1).reduce((current, segment) => {
    if (current == null) return undefined
    return current[segment.replace(/~1/g, '/').replace(/~0/g, '~')]
  }, root)
}

function walk(value, visit) {
  visit(value)
  if (Array.isArray(value)) value.forEach(item => walk(item, visit))
  else if (value && typeof value === 'object') Object.values(value).forEach(item => walk(item, visit))
}

function listFiles(directory) {
  return fs.readdirSync(directory, { withFileTypes: true }).flatMap(entry => {
    const full = path.join(directory, entry.name)
    return entry.isDirectory() ? listFiles(full) : entry.isFile() ? [full] : []
  })
}

function issue(file, kind, message) { return { file, kind, message } }

function print(report) {
  if (!quiet) {
    report.warnings.forEach(warning => console.warn(format('WARN', warning)))
    report.errors.forEach(error => console.error(format('ERROR', error)))
  }
  const summary = `${report.schemaFiles} schema files, ${report.warnings.length} warnings, ${report.errors.length} errors`
  const line = `${report.errors.length === 0 ? 'PASS' : 'FAIL'} schema audit (${summary})`
  if (report.errors.length === 0) console.log(line)
  else console.error(line)
}

function format(level, item) {
  return `${level} [${item.kind}] ${item.file}: ${item.message}`
}

