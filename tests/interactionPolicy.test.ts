import assert from 'node:assert/strict'
import {
  FLEX_ACTIONS,
  FLEX_PLACEMENT_RULES,
  createDefaultFlexWorld,
  createFlexActionRunner,
  flexRegistry,
} from '../src/devices/flex'
import { createAction, RuleEngine, type WorldState } from '../src/kernel'
import { InteractionPolicySystem } from '../src/app/interaction'

const ruleEngine = new RuleEngine(FLEX_PLACEMENT_RULES)
const policySystem = new InteractionPolicySystem({ registry: flexRegistry, ruleEngine })

test('labware stack setup exposes stack items on addressable areas and blocks modules', () => {
  const world = createDefaultFlexWorld()
  const policy = policySystem.evaluate(
    world,
    { kind: 'anchor', anchorId: 'aa:D1' },
    'consumable-setup'
  )

  assert.equal(policy.placementAnchor?.id, 'aa:D1')
  assert.equal(policy.placeableItems.some(item => item.definition.kind === 'labware'), true)
  assert.equal(policy.placeableItems.some(item => item.definition.kind === 'tiprack'), true)
  assert.equal(policy.placeableItems.some(item => item.definition.kind === 'adapter'), true)
  assert.equal(policy.placeableItems.some(item => item.definition.kind === 'module'), false)
  assert.equal(policySystem.canPlace(world, 'module.temperature.v2', 'aa:D1', 'consumable-setup'), false)
})

test('hardware setup exposes replacement hardware on occupied cutouts and blocks consumables', () => {
  const world = createDefaultFlexWorld()
  const fixtureId = world.anchors['cutout:D1'].occupiedBy
  assert.ok(fixtureId)
  const policy = policySystem.evaluate(
    world,
    { kind: 'anchor', anchorId: 'cutout:D1' },
    'hardware-setup'
  )

  assert.equal(policy.placementAnchor, undefined)
  assert.equal(policy.replacementEntity?.id, fixtureId)
  assert.equal(policy.replaceableItems.some(item => item.definition.kind === 'module'), true)
  assert.equal(policy.replaceableItems.some(item => item.definition.kind === 'labware'), false)
  assert.equal(policySystem.canReplace(world, fixtureId, 'module.temperature.v2', 'hardware-setup'), true)
  assert.equal(policySystem.canPlace(world, 'labware.nest.96-wellplate', 'cutout:D1', 'hardware-setup'), false)
})

test('hardware setup replaces the cutout fixture and clears consumable stacks underneath', () => {
  let world = place(createDefaultFlexWorld(), 'adapter.flex.96-tiprack', 'aa:D1')
  const adapterId = world.anchors['aa:D1'].occupiedBy
  const fixtureId = world.anchors['cutout:D1'].occupiedBy
  assert.ok(adapterId)
  assert.ok(fixtureId)

  const policy = policySystem.evaluate(
    world,
    { kind: 'anchor', anchorId: 'cutout:D1' },
    'hardware-setup'
  )

  assert.equal(policy.placementAnchor, undefined)
  assert.equal(policy.replacementEntity?.id, fixtureId)
  assert.equal(policy.replaceableItems.every(item => item.entityId === fixtureId), true)
  assert.equal(policy.replaceableItems.some(item => item.definition.kind === 'module'), true)
  assert.equal(policySystem.shouldShowAnchorProxy(world, 'cutout:D1', 'hardware-setup'), true)
  assert.equal(policySystem.canReplace(world, fixtureId, 'module.temperature.v2', 'hardware-setup'), true)

  world = replace(world, fixtureId, 'module.temperature.v2')
  assert.equal(world.entities[adapterId], undefined)
  assert.equal(world.anchors['aa:D1'], undefined)
  assert.ok(world.anchors['aa:temperatureModuleV2D1'])
})

test('anchor proxy materials distinguish consumable and hardware setup modes', () => {
  const world = createDefaultFlexWorld()
  const labwareStack = policySystem.getAnchorProxyMaterial(world, 'aa:D1', 'consumable-setup')
  const hardware = policySystem.getAnchorProxyMaterial(world, 'cutout:D1', 'hardware-setup')
  const mount = policySystem.getAnchorProxyMaterial(world, 'mount:left', 'hardware-setup')

  assert.equal(labwareStack?.color, '#14b8a6')
  assert.equal(hardware?.color, '#ef4444')
  assert.equal(mount?.color, '#ffb86b')
  assert.notEqual(labwareStack?.edgeColor, hardware?.edgeColor)
})

test('consumable setup resolves from an occupied addressable area to the top stack anchor', () => {
  const world = place(
    createDefaultFlexWorld(),
    'adapter.flex.96-tiprack',
    'aa:D1'
  )
  const adapterId = world.anchors['aa:D1'].occupiedBy
  assert.ok(adapterId)

  const policy = policySystem.evaluate(
    world,
    { kind: 'anchor', anchorId: 'aa:D1' },
    'consumable-setup'
  )

  assert.equal(policy.selectedAnchor?.id, 'aa:D1')
  assert.equal(policy.occupiedEntity?.id, adapterId)
  assert.equal(policy.placementAnchor?.id, `stack:${adapterId}`)
  assert.equal(policy.placeableItems.some(item => item.definition.id === 'labware.flex.tiprack.200'), true)
  assert.equal(policy.placeableItems.some(item => item.definition.kind === 'module'), false)
})

test('stack traversal resolves through module addressable area and adapter to the current top anchor', () => {
  let world = replaceAnchorOccupant(createDefaultFlexWorld(), 'cutout:D1', 'module.temperature.v2')
  const moduleId = world.anchors['cutout:D1'].occupiedBy
  assert.ok(moduleId)
  world = place(world, 'official.labware.opentrons.opentrons_96_deep_well_temp_mod_adapter.v1', 'aa:temperatureModuleV2D1')
  const adapterId = world.anchors['aa:temperatureModuleV2D1'].occupiedBy
  assert.ok(adapterId)

  const policy = policySystem.evaluate(
    world,
    { kind: 'anchor', anchorId: 'aa:temperatureModuleV2D1' },
    'consumable-setup'
  )

  assert.equal(policy.placementAnchor?.id, `stack:${adapterId}`)
  assert.equal(policy.placeableItems.some(item => item.definition.kind === 'labware'), true)
  assert.equal(policy.placeableItems.some(item => item.definition.kind === 'tiprack'), false)
  assert.equal(policy.placeableItems.some(item => item.definition.kind === 'adapter'), false)
})

test('inspect and run locked modes reject placement and removal', () => {
  let world = createDefaultFlexWorld()
  assert.equal(policySystem.canPlace(world, 'labware.nest.96-wellplate', 'aa:D1', 'inspect'), false)
  assert.equal(policySystem.canPlace(world, 'labware.nest.96-wellplate', 'aa:D1', 'run-locked'), false)

  world = place(world, 'labware.nest.96-wellplate', 'aa:D1')
  const labwareId = world.anchors['aa:D1'].occupiedBy
  assert.ok(labwareId)
  assert.equal(policySystem.canRemove(world, labwareId, 'inspect'), false)
  assert.equal(policySystem.canRemove(world, labwareId, 'run-locked'), false)
})

test('removal follows configuration domains', () => {
  let world = replaceAnchorOccupant(createDefaultFlexWorld(), 'cutout:D1', 'module.temperature.v2')
  const moduleId = world.anchors['cutout:D1'].occupiedBy
  assert.ok(moduleId)
  world = place(world, 'labware.nest.96-wellplate', 'aa:temperatureModuleV2D1')
  const labwareId = world.anchors['aa:temperatureModuleV2D1'].occupiedBy
  assert.ok(labwareId)

  assert.equal(policySystem.canRemove(world, moduleId, 'consumable-setup'), false)
  assert.equal(policySystem.canRemove(world, moduleId, 'hardware-setup'), true)
  assert.equal(policySystem.canRemove(world, labwareId, 'consumable-setup'), true)
  assert.equal(policySystem.canRemove(world, labwareId, 'hardware-setup'), false)
})

test('replaceable items follow configuration domains and original anchor', () => {
  let world = replaceAnchorOccupant(createDefaultFlexWorld(), 'cutout:D1', 'module.temperature.v2')
  const moduleId = world.anchors['cutout:D1'].occupiedBy
  assert.ok(moduleId)
  world = place(world, 'labware.nest.96-wellplate', 'aa:temperatureModuleV2D1')
  const labwareId = world.anchors['aa:temperatureModuleV2D1'].occupiedBy
  assert.ok(labwareId)

  const consumablePolicy = policySystem.evaluate(
    world,
    { kind: 'entity', entityId: labwareId },
    'consumable-setup'
  )
  assert.equal(consumablePolicy.replaceableItems.length > 0, true)
  assert.equal(consumablePolicy.replaceableItems.every(item => item.anchorId === 'aa:temperatureModuleV2D1'), true)
  assert.equal(
    consumablePolicy.replaceableItems.some(item => item.definition.id === 'official.labware.opentrons.nest_96_wellplate_200ul_flat.v5'),
    true
  )
  assert.equal(policySystem.canReplace(world, labwareId, 'official.labware.opentrons.nest_96_wellplate_200ul_flat.v5', 'consumable-setup'), true)
  assert.equal(policySystem.canReplace(world, labwareId, 'labware.nest.12-reservoir', 'consumable-setup'), false)
  assert.equal(policySystem.canReplace(world, labwareId, 'labware.nest.12-reservoir', 'hardware-setup'), false)

  const hardwarePolicy = policySystem.evaluate(
    world,
    { kind: 'entity', entityId: moduleId },
    'hardware-setup'
  )
  assert.equal(hardwarePolicy.replaceableItems.some(item => item.definition.kind === 'module'), true)
  assert.equal(policySystem.canReplace(world, moduleId, 'module.heater-shaker.v1', 'hardware-setup'), true)
  assert.equal(policySystem.canReplace(world, moduleId, 'module.heater-shaker.v1', 'consumable-setup'), false)
})

test('anchor proxy visibility follows configuration mode', () => {
  let world = createDefaultFlexWorld()
  assert.equal(policySystem.shouldShowAnchorProxy(world, 'cutout:D1', 'inspect'), false)
  assert.equal(policySystem.shouldShowAnchorProxy(world, 'aa:D1', 'inspect'), false)
  assert.equal(policySystem.shouldShowAnchorProxy(world, 'cutout:D1', 'run-locked'), false)
  assert.equal(policySystem.shouldShowAnchorProxy(world, 'mount:left', 'consumable-setup'), false)
  assert.equal(policySystem.shouldShowAnchorProxy(world, 'mount:left', 'hardware-setup'), true)
  assert.equal(policySystem.shouldShowAnchorProxy(world, 'aa:D1', 'consumable-setup'), true)
  assert.equal(policySystem.shouldShowAnchorProxy(world, 'cutout:D1', 'hardware-setup'), true)
  assert.equal(policySystem.shouldShowAnchorProxy(world, 'aa:D1', 'hardware-setup'), false)

  world = place(world, 'adapter.flex.96-tiprack', 'aa:D1')
  const adapterId = world.anchors['aa:D1'].occupiedBy
  assert.ok(adapterId)
  assert.equal(policySystem.shouldShowAnchorProxy(world, `stack:${adapterId}`, 'consumable-setup'), true)
  assert.equal(policySystem.shouldShowAnchorProxy(world, `stack:${adapterId}`, 'hardware-setup'), false)
})

test('hardware mount policy exposes 96-channel replacement from either pipette mount', () => {
  const world = createDefaultFlexWorld()
  const leftPolicy = policySystem.evaluate(
    world,
    { kind: 'anchor', anchorId: 'mount:left' },
    'hardware-setup'
  )
  const rightPolicy = policySystem.evaluate(
    world,
    { kind: 'anchor', anchorId: 'mount:right' },
    'hardware-setup'
  )

  assert.equal(leftPolicy.replaceableItems.some(item => item.definition.id === 'flex.pipette.96.p1000'), true)
  assert.equal(rightPolicy.replaceableItems.some(item => item.definition.id === 'flex.pipette.96.p200'), true)
  assert.equal(policySystem.canReplace(world, world.anchors['mount:left'].occupiedBy ?? '', 'flex.pipette.96.p1000', 'hardware-setup'), true)
})

test('96-channel pipette hides the secondary right mount proxy while leaving the primary mount interactive', () => {
  const world = place(createDefaultFlexWorld(), 'flex.pipette.96.p1000', 'mount:right')

  assert.equal(policySystem.shouldShowAnchorProxy(world, 'mount:left', 'hardware-setup'), true)
  assert.equal(policySystem.shouldShowAnchorProxy(world, 'mount:right', 'hardware-setup'), false)
  assert.equal(policySystem.shouldShowAnchorProxy(world, 'mount:left', 'consumable-setup'), false)
  assert.equal(policySystem.shouldShowAnchorProxy(world, 'mount:right', 'inspect'), false)
})

test('entity visibility hides labware stack entities only in hardware setup', () => {
  let world = replaceAnchorOccupant(createDefaultFlexWorld(), 'cutout:D1', 'module.temperature.v2')
  const moduleId = world.anchors['cutout:D1'].occupiedBy
  assert.ok(moduleId)
  world = place(world, 'official.labware.opentrons.opentrons_96_deep_well_temp_mod_adapter.v1', 'aa:temperatureModuleV2D1')
  const adapterId = world.anchors['aa:temperatureModuleV2D1'].occupiedBy
  assert.ok(adapterId)
  world = place(world, 'official.labware.opentrons.nest_96_wellplate_2ml_deep.v5', `stack:${adapterId}`)
  const tiprackId = world.anchors[`stack:${adapterId}`].occupiedBy
  assert.ok(tiprackId)

  assert.equal(policySystem.shouldShowEntity(world, moduleId, 'hardware-setup'), true)
  assert.equal(policySystem.shouldShowEntity(world, adapterId, 'hardware-setup'), false)
  assert.equal(policySystem.shouldShowEntity(world, tiprackId, 'hardware-setup'), false)
  assert.equal(policySystem.shouldShowEntity(world, adapterId, 'consumable-setup'), true)
  assert.equal(policySystem.shouldShowEntity(world, tiprackId, 'inspect'), true)
})

test('stack layers describe the selected deck stack for HUD rendering', () => {
  let world = replaceAnchorOccupant(createDefaultFlexWorld(), 'cutout:D1', 'module.temperature.v2')
  const moduleId = world.anchors['cutout:D1'].occupiedBy
  assert.ok(moduleId)
  world = place(world, 'official.labware.opentrons.opentrons_96_deep_well_temp_mod_adapter.v1', 'aa:temperatureModuleV2D1')
  const adapterId = world.anchors['aa:temperatureModuleV2D1'].occupiedBy
  assert.ok(adapterId)
  world = place(world, 'official.labware.opentrons.nest_96_wellplate_2ml_deep.v5', `stack:${adapterId}`)
  const tiprackId = world.anchors[`stack:${adapterId}`].occupiedBy
  assert.ok(tiprackId)

  const policy = policySystem.evaluate(
    world,
    { kind: 'anchor', anchorId: 'aa:temperatureModuleV2D1' },
    'consumable-setup'
  )

  assert.deepEqual(policy.stackLayers.map(layer => layer.anchorId), [
    'aa:temperatureModuleV2D1',
    `stack:${adapterId}`,
    `stack:${tiprackId}`,
  ])
  assert.deepEqual(policy.stackLayers.map(layer => layer.entityKind), [
    'adapter',
    'labware',
    undefined,
  ])
  assert.equal(world.entities[moduleId].kind, 'module')
})

function place(world: WorldState, entityTypeId: string, anchorId: string): WorldState {
  return createFlexActionRunner(flexRegistry, ruleEngine).apply(
    world,
    createAction(FLEX_ACTIONS.placeEntity, { entityTypeId, anchorId })
  ).world
}

function replace(world: WorldState, entityId: string, entityTypeId: string): WorldState {
  return createFlexActionRunner(flexRegistry, ruleEngine).apply(
    world,
    createAction(FLEX_ACTIONS.replaceEntity, { entityId, entityTypeId })
  ).world
}

function replaceAnchorOccupant(world: WorldState, anchorId: string, entityTypeId: string): WorldState {
  const entityId = world.anchors[anchorId].occupiedBy
  assert.ok(entityId)
  return replace(world, entityId, entityTypeId)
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
