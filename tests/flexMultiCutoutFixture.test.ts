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

const actionRunner = createFlexActionRunner(flexRegistry, new RuleEngine(FLEX_PLACEMENT_RULES))
const validator = new FlexStaticConfigurationValidator()

test('thermocycler installs rear and front fixtures as one official group', () => {
  const world = replaceAnchorOccupant(
    createDefaultFlexWorld(),
    'cutout:A1',
    'deck.fixture.thermocyclerModuleV2Rear'
  )

  const rearId = world.anchors['cutout:A1'].occupiedBy
  const frontId = world.anchors['cutout:B1'].occupiedBy
  assert.equal(rearId, 'fixture:A1:thermocyclerModuleV2Rear')
  assert.equal(frontId, 'fixture:B1:thermocyclerModuleV2Front')
  assert.ok(world.entities[rearId])
  assert.ok(world.entities[frontId])
  assert.equal(world.entities[rearId].state?.fixtureInstanceId, world.entities[frontId].state?.fixtureInstanceId)
  assert.deepEqual(world.entities[rearId].state?.fixtureGroupPlan, {
    cutoutA1: 'thermocyclerModuleV2Rear',
    cutoutB1: 'thermocyclerModuleV2Front',
  })
  assert.equal(world.anchors['aa:A1'], undefined)
  assert.equal(world.anchors['aa:B1'], undefined)
  assert.ok(world.anchors['aa:thermocyclerModuleV2'])
  assert.equal(world.anchors['aa:thermocyclerModuleV2'].ownerId, frontId)
  assert.deepEqual(validator.validate(world), [])
})

test('installing either thermocycler fixture creates the same complete group', () => {
  const world = replaceAnchorOccupant(
    createDefaultFlexWorld(),
    'cutout:B1',
    'deck.fixture.thermocyclerModuleV2Front'
  )

  assert.equal(world.anchors['cutout:A1'].occupiedBy, 'fixture:A1:thermocyclerModuleV2Rear')
  assert.equal(world.anchors['cutout:B1'].occupiedBy, 'fixture:B1:thermocyclerModuleV2Front')
  assert.deepEqual(validator.validate(world), [])
})

test('removing one thermocycler part removes the full fixture group', () => {
  const world = replaceAnchorOccupant(
    createDefaultFlexWorld(),
    'cutout:A1',
    'deck.fixture.thermocyclerModuleV2Rear'
  )
  const removed = actionRunner.apply(
    world,
    createAction(FLEX_ACTIONS.removeEntity, {
      entityId: 'fixture:A1:thermocyclerModuleV2Rear',
    })
  ).world

  assert.equal(removed.entities['fixture:A1:thermocyclerModuleV2Rear'], undefined)
  assert.equal(removed.entities['fixture:B1:thermocyclerModuleV2Front'], undefined)
  assert.equal(removed.anchors['cutout:A1'].occupiedBy, undefined)
  assert.equal(removed.anchors['cutout:B1'].occupiedBy, undefined)
  assert.equal(removed.anchors['aa:thermocyclerModuleV2'], undefined)
})

test('replacing a thermocycler group with a single fixture clears both cutouts first', () => {
  const thermocycler = replaceAnchorOccupant(
    createDefaultFlexWorld(),
    'cutout:A1',
    'deck.fixture.thermocyclerModuleV2Rear'
  )
  const replaced = actionRunner.apply(
    thermocycler,
    createAction(FLEX_ACTIONS.replaceEntity, {
      entityId: 'fixture:A1:thermocyclerModuleV2Rear',
      entityTypeId: 'deck.fixture.single-left-slot',
    })
  ).world

  assert.equal(replaced.anchors['cutout:A1'].occupiedBy, 'fixture:A1:singleLeftSlot')
  assert.equal(replaced.anchors['cutout:B1'].occupiedBy, undefined)
  assert.ok(replaced.anchors['aa:A1'])
  assert.equal(replaced.anchors['aa:thermocyclerModuleV2'], undefined)
  assert.equal(replaced.entities['fixture:B1:thermocyclerModuleV2Front'], undefined)
  assert.deepEqual(validator.validate(replaced), [])
})

test('staging-area right slot is single-cutout hardware that exposes base and D4 addressable areas', () => {
  const world = replaceAnchorOccupant(
    createDefaultFlexWorld(),
    'cutout:D3',
    'deck.fixture.staging-area-right-slot'
  )
  const fixtureId = world.anchors['cutout:D3'].occupiedBy
  assert.equal(fixtureId, 'fixture:D3:stagingAreaRightSlot')
  assert.ok(world.anchors['aa:D3'])
  assert.ok(world.anchors['aa:D4'])
  assert.equal(world.anchors['aa:D3'].ownerId, fixtureId)
  assert.equal(world.anchors['aa:D4'].ownerId, fixtureId)
  assert.deepEqual(validator.validate(world), [])
})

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
