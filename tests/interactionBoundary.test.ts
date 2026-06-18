import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const interactionFiles = listFiles(path.join(repoRoot, 'src', 'app', 'interaction'))
  .concat(path.join(repoRoot, 'src', 'kernel', 'contracts', 'interaction.ts'))
  .filter(file => /\.(ts|tsx)$/.test(file))

interactionFiles.forEach(file => {
  const source = fs.readFileSync(file, 'utf8')
  assert.equal(
    /from ['"].*(three|runtime\/three|runtime\\three|react)['"]/.test(source),
    false,
    `${path.relative(repoRoot, file)} must not import renderer or React dependencies`
  )
})

const appSource = fs.readFileSync(path.join(repoRoot, 'src', 'app', 'App.tsx'), 'utf8')
assert.equal(
  /from ['"]\.\.\/runtime\/three['"]/.test(appSource),
  false,
  'App.tsx must not import runtime/three types directly'
)

console.log(`PASS interaction boundary scan (${interactionFiles.length} files)`)

function listFiles(directory: string): string[] {
  return fs.readdirSync(directory, { withFileTypes: true }).flatMap(entry => {
    const fullPath = path.join(directory, entry.name)
    if (entry.isDirectory()) return listFiles(fullPath)
    return entry.isFile() ? [fullPath] : []
  })
}
