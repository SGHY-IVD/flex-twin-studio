import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { APP_COPY, OFFICIAL_I18N_TERMS } from '../src/app/i18n'

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const officialRepoRoot = path.resolve(repoRoot, '..', 'opentrons-source')

test('app copy uses official Opentrons terminology for shared setup terms', () => {
  assert.equal(APP_COPY.en.modes.inspect, OFFICIAL_I18N_TERMS.view.en)
  assert.equal(APP_COPY.zh.modes.inspect, OFFICIAL_I18N_TERMS.view.zh)
  assert.equal(APP_COPY.en.modes['consumable-setup'], OFFICIAL_I18N_TERMS.labware.en)
  assert.equal(APP_COPY.zh.modes['consumable-setup'], OFFICIAL_I18N_TERMS.labware.zh)
  assert.equal(APP_COPY.en.modes['hardware-setup'], OFFICIAL_I18N_TERMS.deckHardware.en)
  assert.equal(APP_COPY.zh.modes['hardware-setup'], OFFICIAL_I18N_TERMS.deckHardware.zh)
  assert.equal(APP_COPY.zh.library.categories.tipRack, OFFICIAL_I18N_TERMS.tipRack.zh)
  assert.equal(APP_COPY.zh.library.categories.tubeRack, OFFICIAL_I18N_TERMS.tubeRack.zh)
  assert.equal(APP_COPY.zh.library.categories.wellPlate, OFFICIAL_I18N_TERMS.wellPlate.zh)
  assert.equal(APP_COPY.zh.library.categories.reservoir, OFFICIAL_I18N_TERMS.reservoir.zh)
})

test('official i18n source references match the adjacent Opentrons checkout when available', () => {
  if (!fs.existsSync(officialRepoRoot)) {
    console.log('SKIP official i18n source check; adjacent opentrons-source checkout not found')
    return
  }

  Object.values(OFFICIAL_I18N_TERMS).forEach(term => {
    assertOfficialSource(term.en, term.source.en)
    assertOfficialSource(term.zh, term.source.zh)
  })
})

function assertOfficialSource(expectedValue: string, sourceRef: string): void {
  if (sourceRef.startsWith('project-defined:')) return
  const [relativeFile, key] = sourceRef.split('#')
  assert.ok(relativeFile, `Invalid source reference ${sourceRef}`)
  assert.ok(key, `Invalid source key ${sourceRef}`)
  const filePath = path.join(officialRepoRoot, relativeFile)
  const source = JSON.parse(fs.readFileSync(filePath, 'utf8')) as Record<string, unknown>
  assert.equal(source[key], expectedValue, `${sourceRef} should match app i18n copy`)
}

function test(name: string, run: () => void): void {
  try {
    run()
    console.log(`PASS ${name}`)
  } catch (error) {
    console.error(`FAIL ${name}`)
    console.error(error instanceof Error ? error.stack : error)
    process.exitCode = 1
  }
}
