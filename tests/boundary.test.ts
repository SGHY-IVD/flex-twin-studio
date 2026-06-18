import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const sourceFiles = listFiles(path.join(repoRoot, 'src')).filter(file => /\.(ts|tsx)$/.test(file))
const forbidden = [
  /\bDeck3D\b/,
  /protocol-simulator/i,
  /DeviceWorldScene/,
  /MotionTimeline/,
  /MotionPlanner/,
  /AssetRegistry/,
  /RunTimeCommand/,
]

sourceFiles.forEach(file => {
  const source = fs.readFileSync(file, 'utf8')
  forbidden.forEach(pattern => {
    assert.equal(pattern.test(source), false, `${path.relative(repoRoot, file)} contains ${pattern}`)
  })
})

console.log(`PASS clean repository boundary scan (${sourceFiles.length} files)`)

function listFiles(directory: string): string[] {
  return fs.readdirSync(directory, { withFileTypes: true }).flatMap(entry => {
    const fullPath = path.join(directory, entry.name)
    if (entry.isDirectory()) return listFiles(fullPath)
    return entry.isFile() ? [fullPath] : []
  })
}
