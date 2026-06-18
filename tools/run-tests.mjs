import { createRequire } from 'node:module'
import fs from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const require = createRequire(import.meta.url)
const vitePath = require.resolve('vite')
const jitiPath = require.resolve('jiti', { paths: [path.dirname(vitePath)] })
const { createJiti } = require(jitiPath)
const jiti = createJiti(import.meta.url)
const projectRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const testsDir = path.join(projectRoot, 'tests')
const testFiles = (await fs.readdir(testsDir))
  .filter(file => file.endsWith('.test.ts'))
  .sort((a, b) => a.localeCompare(b))

for (const file of testFiles) {
  await jiti.import(path.join(testsDir, file))
}
