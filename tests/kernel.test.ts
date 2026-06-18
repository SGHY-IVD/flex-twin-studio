import assert from 'node:assert/strict'
import {
  FLEX_ACTIONS,
  FLEX_PLACEMENT_RULES,
  createDefaultFlexWorld,
  createFlexActionRunner,
  flexRegistry,
} from '../src/devices/flex'
import { DeviceConfigurationValidator, RuleEngine, createAction, projectWorldToRender } from '../src/kernel'

const ruleEngine = new RuleEngine(FLEX_PLACEMENT_RULES)
const actionRunner = createFlexActionRunner(flexRegistry, ruleEngine)

test('default Flex package creates a configurable world with deck and mount anchors', () => {
  const world = createDefaultFlexWorld()
  assert.equal(world.activeDeviceId, 'flex')
  assert.ok(world.entities.flex)
  assert.ok(world.anchors['cutout:A1'])
  assert.ok(world.anchors['aa:A1'])
  assert.equal(world.anchors['cutout:A1'].occupiedBy, 'fixture:A1:singleLeftSlot')
  assert.ok(world.anchors['mount:left'])
  assert.equal(world.anchors['mount:left'].occupiedBy, 'pipette-left')
  assert.equal(world.anchors['mount:gripper'].occupiedBy, 'gripper')
})

test('placement actions mutate WorldState and create stack anchors', () => {
  const world = createDefaultFlexWorld()
  const result = actionRunner.apply(
    world,
    createAction(FLEX_ACTIONS.placeEntity, {
      entityTypeId: 'labware.nest.96-wellplate',
      anchorId: 'aa:A1',
    })
  )
  const placedId = result.world.anchors['aa:A1'].occupiedBy
  assert.ok(placedId)
  assert.equal(result.world.entities[placedId].typeId, 'labware.nest.96-wellplate')
  assert.ok(result.world.anchors[`stack:${placedId}`])
})

test('replace action swaps an attached entity at its original anchor', () => {
  const placed = actionRunner.apply(
    createDefaultFlexWorld(),
    createAction(FLEX_ACTIONS.placeEntity, {
      entityTypeId: 'labware.nest.96-wellplate',
      anchorId: 'aa:A1',
    })
  ).world
  const originalId = placed.anchors['aa:A1'].occupiedBy
  assert.ok(originalId)

  const replaced = actionRunner.apply(
    placed,
    createAction(FLEX_ACTIONS.replaceEntity, {
      entityId: originalId,
      entityTypeId: 'labware.nest.12-reservoir',
    })
  ).world
  const replacementId = replaced.anchors['aa:A1'].occupiedBy
  assert.ok(replacementId)
  assert.notEqual(replacementId, originalId)
  assert.equal(replaced.entities[originalId], undefined)
  assert.equal(replaced.entities[replacementId].typeId, 'labware.nest.12-reservoir')
  assert.equal(replaced.entities[replacementId].anchorId, 'aa:A1')
  assert.equal(replaced.selection?.selectedEntityId, replacementId)
})

test('replace action removes the selected entity tree before placing replacement', () => {
  let world = replaceAnchorOccupant(createDefaultFlexWorld(), 'cutout:A1', 'module.temperature.v2')
  const moduleId = world.anchors['cutout:A1'].occupiedBy
  assert.ok(moduleId)
  world = actionRunner.apply(
    world,
    createAction(FLEX_ACTIONS.placeEntity, {
      entityTypeId: 'official.labware.opentrons.opentrons_96_deep_well_temp_mod_adapter.v1',
      anchorId: 'aa:temperatureModuleV2A1',
    })
  ).world
  const adapterId = world.anchors['aa:temperatureModuleV2A1'].occupiedBy
  assert.ok(adapterId)
  world = actionRunner.apply(
    world,
    createAction(FLEX_ACTIONS.placeEntity, {
      entityTypeId: 'official.labware.opentrons.nest_96_wellplate_2ml_deep.v5',
      anchorId: `stack:${adapterId}`,
    })
  ).world
  const tiprackId = world.anchors[`stack:${adapterId}`].occupiedBy
  assert.ok(tiprackId)

  const replaced = actionRunner.apply(
    world,
    createAction(FLEX_ACTIONS.replaceEntity, {
      entityId: moduleId,
      entityTypeId: 'module.heater-shaker.v1',
    })
  ).world
  const replacementId = replaced.anchors['cutout:A1'].occupiedBy

  assert.ok(replacementId)
  assert.notEqual(replacementId, moduleId)
  assert.equal(replaced.entities[moduleId], undefined)
  assert.equal(replaced.entities[adapterId], undefined)
  assert.equal(replaced.entities[tiprackId], undefined)
  assert.equal(replaced.anchors['aa:temperatureModuleV2A1'], undefined)
  assert.equal(replaced.anchors[`stack:${adapterId}`], undefined)
  assert.ok(replaced.anchors['aa:heaterShakerV1A1'])
  assert.equal(replaced.entities[replacementId].typeId, 'module.heater-shaker.v1')
  assert.equal(replaced.selection?.selectedEntityId, replacementId)
  assert.deepEqual(new DeviceConfigurationValidator().validate(replaced), [])
})

test('hardware replacement clears labware stacks under the replaced cutout fixture', () => {
  let world = actionRunner.apply(
    createDefaultFlexWorld(),
    createAction(FLEX_ACTIONS.placeEntity, {
      entityTypeId: 'adapter.flex.96-tiprack',
      anchorId: 'aa:A1',
    })
  ).world
  const adapterId = world.anchors['aa:A1'].occupiedBy
  assert.ok(adapterId)
  world = actionRunner.apply(
    world,
    createAction(FLEX_ACTIONS.placeEntity, {
      entityTypeId: 'labware.flex.tiprack.200',
      anchorId: `stack:${adapterId}`,
    })
  ).world
  const tiprackId = world.anchors[`stack:${adapterId}`].occupiedBy
  assert.ok(tiprackId)

  const replaced = actionRunner.apply(
    world,
    createAction(FLEX_ACTIONS.replaceEntity, {
      entityId: world.anchors['cutout:A1'].occupiedBy,
      entityTypeId: 'module.temperature.v2',
    })
  ).world
  const moduleId = replaced.anchors['cutout:A1'].occupiedBy

  assert.ok(moduleId)
  assert.equal(replaced.entities[moduleId].typeId, 'module.temperature.v2')
  assert.equal(replaced.entities[adapterId], undefined)
  assert.equal(replaced.entities[tiprackId], undefined)
  assert.equal(replaced.anchors['aa:A1'], undefined)
  assert.ok(replaced.anchors['aa:temperatureModuleV2A1'])
  assert.equal(replaced.anchors[`stack:${adapterId}`], undefined)
  assert.equal(replaced.selection?.selectedEntityId, moduleId)
  assert.deepEqual(new DeviceConfigurationValidator().validate(replaced), [])
})

test('96-channel pipette installs as one left-primary entity occupying both pipette mounts', () => {
  const world = actionRunner.apply(
    createDefaultFlexWorld(),
    createAction(FLEX_ACTIONS.placeEntity, {
      entityTypeId: 'flex.pipette.96.p1000',
      anchorId: 'mount:right',
    })
  ).world
  const p96Id = world.anchors['mount:left'].occupiedBy

  assert.ok(p96Id)
  assert.equal(world.anchors['mount:right'].occupiedBy, p96Id)
  assert.equal(world.entities[p96Id].typeId, 'flex.pipette.96.p1000')
  assert.equal(world.entities[p96Id].anchorId, 'mount:left')
  assert.equal(world.entities[p96Id].state?.primaryAnchorId, 'mount:left')
  assert.deepEqual(world.entities[p96Id].state?.occupiedAnchorIds, ['mount:left', 'mount:right'])
  assert.equal(world.entities['pipette-left'], undefined)
  assert.equal(world.entities['pipette-right'], undefined)
  assert.deepEqual(new DeviceConfigurationValidator().validate(world), [])
})

test('removing a 96-channel pipette releases both hardware mounts', () => {
  let world = actionRunner.apply(
    createDefaultFlexWorld(),
    createAction(FLEX_ACTIONS.placeEntity, {
      entityTypeId: 'flex.pipette.96.p200',
      anchorId: 'mount:left',
    })
  ).world
  const p96Id = world.anchors['mount:left'].occupiedBy
  assert.ok(p96Id)

  world = actionRunner.apply(
    world,
    createAction(FLEX_ACTIONS.removeEntity, {
      entityId: p96Id,
    })
  ).world

  assert.equal(world.anchors['mount:left'].occupiedBy, undefined)
  assert.equal(world.anchors['mount:right'].occupiedBy, undefined)
  assert.equal(world.entities[p96Id], undefined)
  assert.deepEqual(new DeviceConfigurationValidator().validate(world), [])
})

test('rule engine rejects incompatible placements', () => {
  const world = createDefaultFlexWorld()
  const definition = flexRegistry.getEntityType('module.temperature.v2')
  assert.ok(definition)
  const entity = {
    id: 'candidate',
    kind: definition.kind,
    typeId: definition.id,
    label: definition.label,
    enabled: true,
    capabilities: definition.capabilities.map(kind => ({ kind })),
  }
  const result = ruleEngine.canPlace(world, entity, 'mount:left')
  assert.equal(result.ok, false)
})

test('device configuration validator reports broken attachment references', () => {
  const validator = new DeviceConfigurationValidator()
  const world = createDefaultFlexWorld()
  assert.deepEqual(validator.validate(world), [])

  const broken = {
    ...world,
    anchors: {
      ...world.anchors,
      'aa:D1': {
        ...world.anchors['aa:D1'],
        occupiedBy: 'missing-entity',
      },
    },
  }
  const issues = validator.validate(broken)
  assert.equal(issues.some(issue => issue.id === 'anchor.aa:D1.occupied-entity-missing'), true)
})

test('device configuration validator reports parent mismatch and invalid stack order', () => {
  const validator = new DeviceConfigurationValidator()
  let world = actionRunner.apply(
    createDefaultFlexWorld(),
    createAction(FLEX_ACTIONS.placeEntity, {
      entityTypeId: 'labware.nest.96-wellplate',
      anchorId: 'aa:A1',
    })
  ).world
  const labwareId = world.anchors['aa:A1'].occupiedBy
  assert.ok(labwareId)
  world = {
    ...world,
    entities: {
      ...world.entities,
      [labwareId]: {
        ...world.entities[labwareId],
        parentId: 'pipette-left',
      },
      'invalid-adapter': {
        id: 'invalid-adapter',
        kind: 'adapter',
        typeId: 'adapter.flex.96-tiprack',
        label: 'Invalid adapter',
        enabled: true,
        parentId: labwareId,
        anchorId: `stack:${labwareId}`,
        capabilities: [{ kind: 'placeable' }, { kind: 'stackable' }],
      },
    },
    anchors: {
      ...world.anchors,
      [`stack:${labwareId}`]: {
        ...world.anchors[`stack:${labwareId}`],
        accepts: ['adapter', 'labware', 'tiprack', 'lid'],
        occupiedBy: 'invalid-adapter',
      },
    },
  }

  const issues = validator.validate(world)
  assert.equal(issues.some(issue => issue.id === `entity.${labwareId}.parent-anchor-owner-mismatch`), true)
  assert.equal(issues.some(issue => issue.id === `anchor.stack:${labwareId}.stack-relationship-invalid`), true)
})

test('render projection exposes entities and selectable deck anchors', () => {
  const world = createDefaultFlexWorld()
  const render = projectWorldToRender(world, flexRegistry)
  assert.ok(render.entities['render:flex'])
  assert.ok(render.entities['render:anchor:cutout:A1'])
  assert.ok(render.entities['render:anchor:aa:A1'])
  assert.equal(render.entities['render:anchor:cutout:A1'].selectable?.targetId, 'cutout:A1')
  assert.equal(render.entities['render:anchor:aa:A1'].selectable?.targetId, 'aa:A1')
})

function replaceAnchorOccupant(world: ReturnType<typeof createDefaultFlexWorld>, anchorId: string, entityTypeId: string) {
  const entityId = world.anchors[anchorId].occupiedBy
  assert.ok(entityId)
  return actionRunner.apply(
    world,
    createAction(FLEX_ACTIONS.replaceEntity, {
      entityId,
      entityTypeId,
    })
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
