import assert from 'node:assert/strict'
import {
  FLEX_ACTIONS,
  FLEX_PLACEMENT_RULES,
  FlexStaticConfigurationValidator,
  createDefaultFlexWorld,
  createFlexActionRunner,
  flexRegistry,
} from '../src/devices/flex'
import { RuleEngine, createAction, type WorldState } from '../src/kernel'

const ruleEngine = new RuleEngine(FLEX_PLACEMENT_RULES)
const actionRunner = createFlexActionRunner(flexRegistry, ruleEngine)
const validator = new FlexStaticConfigurationValidator()

test('addressable areas accept adapter labware and tiprack but not modules', () => {
  const world = createDefaultFlexWorld()
  assertCanPlace(world, 'official.labware.opentrons.opentrons_flex_96_tiprack_adapter.v1', 'aa:D1', true)
  assertCanPlace(world, 'official.labware.opentrons.nest_96_wellplate_200ul_flat.v5', 'aa:D1', true)
  assertCanPlace(world, 'official.labware.opentrons.opentrons_flex_96_tiprack_200ul.v1', 'aa:D1', true)
  assertCanPlace(world, 'module.temperature.v2', 'aa:D1', false)
})

test('adapter stack top accepts labware and tiprack but not adapter or lid', () => {
  const world = place(
    createDefaultFlexWorld(),
    'official.labware.opentrons.opentrons_96_flat_bottom_adapter.v1',
    'aa:D1'
  )
  const adapterId = world.anchors['aa:D1'].occupiedBy
  assert.ok(adapterId)
  assertCanPlace(world, 'official.labware.opentrons.nest_96_wellplate_200ul_flat.v5', `stack:${adapterId}`, true)
  assertCanPlace(world, 'official.labware.opentrons.opentrons_flex_96_tiprack_200ul.v1', `stack:${adapterId}`, false)
  assertCanPlace(world, 'official.labware.opentrons.opentrons_96_pcr_adapter.v1', `stack:${adapterId}`, false)
  assertCanPlace(world, 'official.labware.opentrons.opentrons_tough_universal_lid.v2', `stack:${adapterId}`, false)
  assert.deepEqual(validator.validate(world), [])
})

test('official adapter compatibility follows stackingOffsetWithLabware', () => {
  const flatAdapterWorld = place(
    createDefaultFlexWorld(),
    'official.labware.opentrons.opentrons_96_flat_bottom_adapter.v1',
    'aa:D1'
  )
  const flatAdapterId = flatAdapterWorld.anchors['aa:D1'].occupiedBy
  assert.ok(flatAdapterId)
  assertCanPlace(flatAdapterWorld, 'official.labware.opentrons.nest_96_wellplate_200ul_flat.v5', `stack:${flatAdapterId}`, true)
  assertCanPlace(flatAdapterWorld, 'official.labware.opentrons.nest_96_wellplate_2ml_deep.v5', `stack:${flatAdapterId}`, false)

  const deepAdapterWorld = place(
    createDefaultFlexWorld(),
    'official.labware.opentrons.opentrons_96_deep_well_temp_mod_adapter.v1',
    'aa:D1'
  )
  const deepAdapterId = deepAdapterWorld.anchors['aa:D1'].occupiedBy
  assert.ok(deepAdapterId)
  assertCanPlace(deepAdapterWorld, 'official.labware.opentrons.nest_96_wellplate_2ml_deep.v5', `stack:${deepAdapterId}`, true)
  assertCanPlace(deepAdapterWorld, 'official.labware.opentrons.nest_96_wellplate_200ul_flat.v5', `stack:${deepAdapterId}`, false)
})

test('module compatibility follows Protocol Designer style module allowlists', () => {
  const world = replaceAnchorOccupant(createDefaultFlexWorld(), 'cutout:D1', 'module.temperature.v2')
  assertCanPlace(world, 'official.labware.opentrons.opentrons_96_deep_well_temp_mod_adapter.v1', 'aa:temperatureModuleV2D1', true)
  assertCanPlace(world, 'official.labware.opentrons.opentrons_flex_96_tiprack_adapter.v1', 'aa:temperatureModuleV2D1', false)
})

test('labware and tiprack stack tops accept lids only', () => {
  const labwareWorld = place(
    createDefaultFlexWorld(),
    'official.labware.opentrons.nest_96_wellplate_200ul_flat.v5',
    'aa:D1'
  )
  const labwareId = labwareWorld.anchors['aa:D1'].occupiedBy
  assert.ok(labwareId)
  assertCanPlace(labwareWorld, 'official.labware.opentrons.opentrons_tough_universal_lid.v2', `stack:${labwareId}`, true)
  assertCanPlace(labwareWorld, 'official.labware.opentrons.nest_12_reservoir_15ml.v3', `stack:${labwareId}`, false)
  assertCanPlace(labwareWorld, 'official.labware.opentrons.opentrons_96_pcr_adapter.v1', `stack:${labwareId}`, false)

  const tiprackWorld = place(
    createDefaultFlexWorld(),
    'official.labware.opentrons.opentrons_flex_96_tiprack_200ul.v1',
    'aa:D2'
  )
  const tiprackId = tiprackWorld.anchors['aa:D2'].occupiedBy
  assert.ok(tiprackId)
  assertCanPlace(tiprackWorld, 'official.labware.opentrons.opentrons_flex_tiprack_lid.v1', `stack:${tiprackId}`, true)
  assertCanPlace(tiprackWorld, 'official.labware.opentrons.opentrons_flex_96_tiprack_1000ul.v1', `stack:${tiprackId}`, false)
})

test('occupied anchors and stack tops cannot receive another placement', () => {
  let world = place(
    createDefaultFlexWorld(),
    'official.labware.opentrons.nest_96_wellplate_200ul_flat.v5',
    'aa:D1'
  )
  const labwareId = world.anchors['aa:D1'].occupiedBy
  assert.ok(labwareId)
  world = place(world, 'official.labware.opentrons.opentrons_tough_universal_lid.v2', `stack:${labwareId}`)

  assertCanPlace(world, 'official.labware.opentrons.nest_12_reservoir_15ml.v3', 'aa:D1', false)
  assertCanPlace(world, 'official.labware.opentrons.opentrons_flex_tiprack_lid.v1', `stack:${labwareId}`, false)
  assert.deepEqual(validator.validate(world), [])
})

function assertCanPlace(world: WorldState, entityTypeId: string, anchorId: string, expected: boolean): void {
  const definition = flexRegistry.getEntityType(entityTypeId)
  const anchor = world.anchors[anchorId]
  assert.ok(definition)
  assert.ok(anchor)
  const result = ruleEngine.canPlace(
    world,
    {
      id: `candidate:${entityTypeId}`,
      kind: definition.kind,
      typeId: definition.id,
      label: definition.label,
      enabled: true,
      parentId: anchor.ownerId,
      anchorId: anchor.id,
      capabilities: definition.capabilities.map(kind => ({ kind })),
    },
    anchorId
  )
  assert.equal(result.ok, expected, result.reason)
}

function place(world: WorldState, entityTypeId: string, anchorId: string): WorldState {
  return actionRunner.apply(
    world,
    createAction(FLEX_ACTIONS.placeEntity, { entityTypeId, anchorId })
  ).world
}

function replaceAnchorOccupant(world: WorldState, anchorId: string, entityTypeId: string): WorldState {
  const entityId = world.anchors[anchorId].occupiedBy
  assert.ok(entityId)
  return actionRunner.apply(
    world,
    createAction(FLEX_ACTIONS.replaceEntity, { entityId, entityTypeId })
  ).world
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
