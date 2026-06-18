import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import {
  inferRegionIdFromMaterialName,
  inferSurfaceRoleFromMaterialName,
} from '../src/kernel'

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const catalogPath = path.join(repoRoot, 'assets', 'material-archetypes', 'flex-material-archetypes.json')
const catalog = JSON.parse(fs.readFileSync(catalogPath, 'utf8')) as MaterialArchetypeCatalog

assert.equal(catalog.schemaVersion, 1)
assert.equal(catalog.id, 'flex.material-archetypes')

const archetypesById = new Map(catalog.archetypes.map(archetype => [archetype.id, archetype]))
;['labware', 'tiprack', 'adapter', 'lid', 'module', 'deck-fixture', 'robot', 'pipette', 'gripper'].forEach(id => {
  assert.ok(archetypesById.has(id), `expected material archetype ${id}`)
})

const allSlots = catalog.archetypes.flatMap(archetype => archetype.slots)
catalog.archetypes.forEach(archetype => {
  assert.equal(new Set(archetype.slots).size, archetype.slots.length, `${archetype.id} slots should be unique`)
})
allSlots.forEach(slot => {
  assert.match(slot, /^MAT_[A-Z0-9_]+$/, `${slot} should use project material naming`)
})

assertArchetypeIncludes('labware', [
  'MAT_LABWARE_BODY_REFERENCE',
  'MAT_LABWARE_WELL_SURFACE',
  'MAT_INTERACTIVE_WELL_SURFACE',
  'MAT_DEBUG_A1_MARKER',
])
assertArchetypeIncludes('tiprack', [
  'MAT_TIPRACK_BASE_BLACK',
  'MAT_TIP_1000UL_BLUE',
  'MAT_TIP_200UL_YELLOW',
  'MAT_TIP_50UL_WHITE',
  'MAT_TIP_20UL_GREEN',
])
assertArchetypeIncludes('module', [
  'MAT_MODULE_TOP_PLATE',
  'MAT_INTERACTIVE_MODULE_LID',
  'MAT_STATE_SCREEN_CONTENT',
])
assertArchetypeIncludes('robot', [
  'MAT_SCREEN_GLASS',
  'MAT_INTERACTIVE_SCREEN',
  'MAT_STATE_LED',
])
assertArchetypeIncludes('pipette', ['MAT_PIPETTE_NOZZLE', 'MAT_DEBUG_NOZZLE_A1'])
assertArchetypeIncludes('gripper', ['MAT_GRIPPER_GRIP_PAD', 'MAT_INTERACTIVE_GRIPPER_JAW_PAD'])

assert.equal(inferSurfaceRoleFromMaterialName('MAT_INTERACTIVE_WELL_SURFACE'), 'well')
assert.equal(inferRegionIdFromMaterialName('MAT_INTERACTIVE_WELL_SURFACE'), 'well_surface')
assert.equal(inferSurfaceRoleFromMaterialName('MAT_INTERACTIVE_MODULE_LID'), 'visual')
assert.equal(inferRegionIdFromMaterialName('MAT_INTERACTIVE_MODULE_LID'), 'module_lid')
assert.equal(inferSurfaceRoleFromMaterialName('MAT_INTERACTIVE_SCREEN'), 'screen')

console.log('PASS material archetype catalog')

function assertArchetypeIncludes(id: string, slots: readonly string[]): void {
  const archetype = archetypesById.get(id)
  assert.ok(archetype, `expected archetype ${id}`)
  slots.forEach(slot => {
    assert.ok(archetype.slots.includes(slot), `${id} should include ${slot}`)
  })
}

interface MaterialArchetypeCatalog {
  readonly schemaVersion: 1
  readonly id: string
  readonly archetypes: readonly MaterialArchetype[]
}

interface MaterialArchetype {
  readonly id: string
  readonly slots: readonly string[]
}
