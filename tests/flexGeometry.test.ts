import assert from 'node:assert/strict'
import {
  FLEX_ACTIONS,
  FLEX_DECK,
  FLEX_PLACEMENT_RULES,
  FLEX_RENDER_VIEWPORT,
  FLEX_ROBOT,
  createDefaultFlexWorld,
  createFlexActionRunner,
  flexRegistry,
} from '../src/devices/flex'
import { RuleEngine, TransformResolver, createAction, projectWorldToRender, type WorldState } from '../src/kernel'
import { projectDeviceMmToThreePosition } from '../src/runtime/three'
import { InteractionPolicySystem } from '../src/app/interaction'

const ruleEngine = new RuleEngine(FLEX_PLACEMENT_RULES)
const actionRunner = createFlexActionRunner(flexRegistry, ruleEngine)

test('Flex cutout anchors use official OT-3 cutout origins', () => {
  const world = createDefaultFlexWorld()
  assert.deepEqual(world.anchors['cutout:D1'].transform.position, { x: 0, y: 0, z: 0 })
  assert.deepEqual(world.anchors['cutout:D2'].transform.position, { x: 164, y: 0, z: 0 })
  assert.deepEqual(world.anchors['cutout:C1'].transform.position, { x: 0, y: 107, z: 0 })
  assert.deepEqual(world.anchors['cutout:A3'].transform.position, { x: 328, y: 321, z: 0 })
})

test('default deck fixtures expose addressable areas from their cutout origins', () => {
  const world = createDefaultFlexWorld()
  assert.equal(world.anchors['cutout:D1'].occupiedBy, 'fixture:D1:singleLeftSlot')
  assert.equal(world.anchors['aa:D1'].ownerId, 'fixture:D1:singleLeftSlot')
  assert.deepEqual(world.anchors['aa:D1'].transform.position, { x: 0, y: 0, z: 0 })
  assert.deepEqual(world.anchors['aa:D1'].bounds?.center, { x: 64, y: 43, z: 6 })
  assert.deepEqual(world.anchors['aa:D1'].bounds?.size, { x: 128, y: 86, z: 3 })

  const render = projectWorldToRender(world, flexRegistry)
  assert.deepEqual(render.entities['render:anchor:cutout:D1'].transform.position, { x: 64, y: 43, z: 8 })
  assert.deepEqual(render.entities['render:anchor:aa:D1'].transform.position, { x: 64, y: 43, z: 6 })
})

test('render projection can hide interaction proxies for inspect mode', () => {
  const world = createDefaultFlexWorld()
  const visible = projectWorldToRender(world, flexRegistry)
  const hidden = projectWorldToRender(world, flexRegistry, { interactionProxies: 'hidden' })

  assert.equal(visible.entities['render:flex'].selectable?.enabled, false)
  assert.ok(visible.entities['render:anchor:cutout:D1'])
  assert.equal(visible.entities['render:anchor:cutout:D1'].selectable?.enabled, true)
  assert.ok(visible.entities['render:anchor:aa:D1'])
  assert.equal(hidden.entities['render:anchor:cutout:D1'], undefined)
  assert.equal(hidden.entities['render:anchor:aa:D1'], undefined)
  assert.ok(hidden.entities['render:flex'])
  assert.ok(hidden.entities['render:pipette-left'])
})

test('render projection filters cutout and addressable-area proxies by interaction policy', () => {
  const policySystem = new InteractionPolicySystem({ registry: flexRegistry, ruleEngine })
  const withModule = replaceAnchorOccupant(createDefaultFlexWorld(), 'cutout:D1', 'module.temperature.v2')
  const moduleId = withModule.anchors['cutout:D1'].occupiedBy
  assert.ok(moduleId)

  const consumable = projectWorldToRender(withModule, flexRegistry, {
    shouldShowAnchorProxy: anchorId => policySystem.shouldShowAnchorProxy(withModule, anchorId, 'consumable-setup'),
  })
  const hardware = projectWorldToRender(withModule, flexRegistry, {
    shouldShowAnchorProxy: anchorId => policySystem.shouldShowAnchorProxy(withModule, anchorId, 'hardware-setup'),
  })

  assert.ok(consumable.entities['render:anchor:aa:temperatureModuleV2D1'])
  assert.equal(consumable.entities['render:anchor:cutout:D1'], undefined)
  assert.equal(consumable.entities['render:anchor:mount:left'], undefined)
  assert.ok(hardware.entities['render:anchor:cutout:D1'])
  assert.ok(hardware.entities['render:anchor:mount:left'])
  assert.equal(hardware.entities['render:anchor:aa:temperatureModuleV2D1'], undefined)
})

test('render projection can hide consumable entities without mutating world state', () => {
  const policySystem = new InteractionPolicySystem({ registry: flexRegistry, ruleEngine })
  let world = replaceAnchorOccupant(createDefaultFlexWorld(), 'cutout:D1', 'module.temperature.v2')
  const moduleId = world.anchors['cutout:D1'].occupiedBy
  assert.ok(moduleId)
  world = actionRunner.apply(
    world,
    createAction(FLEX_ACTIONS.placeEntity, {
      entityTypeId: 'official.labware.opentrons.opentrons_96_deep_well_temp_mod_adapter.v1',
      anchorId: 'aa:temperatureModuleV2D1',
    })
  ).world
  const adapterId = world.anchors['aa:temperatureModuleV2D1'].occupiedBy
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

  const hardware = projectWorldToRender(world, flexRegistry, {
    shouldShowEntity: entityId => policySystem.shouldShowEntity(world, entityId, 'hardware-setup'),
    shouldShowAnchorProxy: anchorId => policySystem.shouldShowAnchorProxy(world, anchorId, 'hardware-setup'),
  })
  const consumable = projectWorldToRender(world, flexRegistry, {
    shouldShowEntity: entityId => policySystem.shouldShowEntity(world, entityId, 'consumable-setup'),
    shouldShowAnchorProxy: anchorId => policySystem.shouldShowAnchorProxy(world, anchorId, 'consumable-setup'),
  })

  assert.ok(hardware.entities[`render:${moduleId}`])
  assert.equal(hardware.entities[`render:${adapterId}`], undefined)
  assert.equal(hardware.entities[`render:${tiprackId}`], undefined)
  assert.equal(hardware.entities[`render:anchor:stack:${adapterId}`], undefined)
  assert.ok(consumable.entities[`render:${adapterId}`])
  assert.ok(consumable.entities[`render:${tiprackId}`])
  assert.ok(world.entities[adapterId])
  assert.ok(world.entities[tiprackId])
  assert.ok(Object.values(hardware.entities).every(entity => entity.parentId == null || hardware.entities[entity.parentId] != null))
})

test('hardware projection keeps cutout proxy visible over hidden consumables', () => {
  const policySystem = new InteractionPolicySystem({ registry: flexRegistry, ruleEngine })
  const world = actionRunner.apply(
    createDefaultFlexWorld(),
    createAction(FLEX_ACTIONS.placeEntity, {
      entityTypeId: 'official.labware.opentrons.opentrons_96_deep_well_temp_mod_adapter.v1',
      anchorId: 'aa:D1',
    })
  ).world
  const adapterId = world.anchors['aa:D1'].occupiedBy
  assert.ok(adapterId)

  const hardware = projectWorldToRender(world, flexRegistry, {
    shouldShowEntity: entityId => policySystem.shouldShowEntity(world, entityId, 'hardware-setup'),
    shouldShowAnchorProxy: anchorId => policySystem.shouldShowAnchorProxy(world, anchorId, 'hardware-setup'),
    getAnchorProxyMaterial: anchorId => policySystem.getAnchorProxyMaterial(world, anchorId, 'hardware-setup'),
  })

  assert.equal(hardware.entities[`render:${adapterId}`], undefined)
  assert.ok(hardware.entities['render:anchor:cutout:D1'])
  assert.equal(hardware.entities['render:anchor:cutout:D1'].material?.color, '#ef4444')
  assert.equal(hardware.entities['render:anchor:cutout:D1'].selectable?.targetId, 'cutout:D1')
})

test('Flex hardware mounts are derived from carriage home plus official mount offsets', () => {
  const world = createDefaultFlexWorld()
  assert.deepEqual(FLEX_ROBOT.mountOffsetsFromCarriageCenter.left, { x: -13.5, y: -60.5, z: 255.675 })
  assert.deepEqual(FLEX_ROBOT.mountOffsetsFromCarriageCenter.right, { x: 40.5, y: -60.5, z: 255.675 })
  assert.deepEqual(FLEX_ROBOT.mountOffsetsFromCarriageCenter.gripper, { x: 84.55, y: -12.75, z: 93.85 })
  assert.deepEqual(world.anchors['mount:left'].transform.position, { x: 463.7, y: 433.3, z: 509.15 })
  assert.deepEqual(world.anchors['mount:right'].transform.position, { x: 517.7, y: 433.3, z: 509.15 })
  assert.deepEqual(world.anchors['mount:gripper'].transform.position, { x: 561.75, y: 481.05, z: 347.325 })
})

test('Flex render viewport center comes from the official deck footprint', () => {
  assert.deepEqual(FLEX_DECK.cornerOffsetFromRobotOrigin, { x: -204.31, y: -76.59, z: 0 })
  assert.deepEqual(FLEX_RENDER_VIEWPORT.center, { x: 228, y: 203.5, z: 0 })
})

test('device-mm projection keeps official positive Y moving toward the deck rear', () => {
  assert.deepEqual(
    projectDeviceMmToThreePosition({ x: 228, y: 203.5, z: 0 }, FLEX_RENDER_VIEWPORT.center),
    { x: 0, y: 0, z: 0 }
  )
  assert.deepEqual(
    projectDeviceMmToThreePosition({ x: 228, y: 310.5, z: 0 }, FLEX_RENDER_VIEWPORT.center),
    { x: 0, y: 107, z: 0 }
  )
})

test('modules replace cutout fixtures and expose module addressable areas', () => {
  const result = {
    world: replaceAnchorOccupant(createDefaultFlexWorld(), 'cutout:D1', 'module.temperature.v2'),
  }
  const placedId = result.world.anchors['cutout:D1'].occupiedBy
  assert.ok(placedId)
  assert.equal(result.world.entities[placedId].parentId, 'flex')
  assert.equal(result.world.entities[placedId].anchorId, 'cutout:D1')
  assert.equal(result.world.anchors['aa:D1'], undefined)
  assert.ok(result.world.anchors['aa:temperatureModuleV2D1'])
  assert.deepEqual(result.world.entities[placedId].transform?.position, { x: 0, y: 0, z: 0 })
  assert.deepEqual(result.world.entities[placedId].bounds?.center, { x: 64, y: 43, z: 4.5 })

  const transforms = new TransformResolver(result.world)
  assert.deepEqual(transforms.resolveEntityWorldTransform(placedId).position, { x: 0, y: 0, z: 0 })
  assert.deepEqual(transforms.resolveAnchorWorldTransform('aa:temperatureModuleV2D1').position, { x: 0, y: 0, z: 9 })
  assert.deepEqual(transforms.resolveEntityVisualTransform(placedId).position, { x: 64, y: 43, z: 4.5 })

  const render = projectWorldToRender(result.world, flexRegistry)
  assert.equal(render.entities[`render:${placedId}`].parentId, 'render:flex')
  assert.equal(render.entities[`render:${placedId}`].transform.frame, 'local-mm')
  assert.deepEqual(render.entities[`render:${placedId}`].transform.position, { x: 0, y: 0, z: 0 })
  assert.deepEqual(render.entities[`render:${placedId}`].visualOffset, { x: 64, y: 43, z: 4.5 })
})

test('anchored tools resolve through mount anchors instead of storing absolute positions', () => {
  const world = createDefaultFlexWorld()
  const transforms = new TransformResolver(world)

  assert.deepEqual(world.entities['pipette-left'].transform?.position, { x: 0, y: 0, z: 0 })
  assert.equal(world.entities['pipette-left'].parentId, 'flex')
  assert.equal(world.entities['pipette-left'].anchorId, 'mount:left')
  assert.deepEqual(transforms.resolveEntityWorldTransform('pipette-left').position, { x: 463.7, y: 433.3, z: 509.15 })

  const render = projectWorldToRender(world, flexRegistry)
  assert.equal(render.entities['render:pipette-left'].parentId, 'render:flex')
  assert.equal(render.entities['render:pipette-left'].transform.frame, 'local-mm')
  assert.deepEqual(render.entities['render:pipette-left'].transform.position, { x: 463.7, y: 433.3, z: 509.15 })
})

test('hardware library includes official thumbnails and 96-channel pipette options', () => {
  const single = flexRegistry.getEntityType('flex.pipette.single')
  const p100096 = flexRegistry.getEntityType('flex.pipette.96.p1000')
  const p20096 = flexRegistry.getEntityType('flex.pipette.96.p200')
  const temperature = flexRegistry.getEntityType('module.temperature.v2')

  assert.ok(single?.thumbnailUrl?.includes('hardware-images/flex_pipette_single'))
  assert.ok(p100096?.thumbnailUrl?.includes('hardware-images/flex_pipette_96_p1000'))
  assert.ok(p100096?.tags?.includes('officialName:p1000_96'))
  assert.ok(p20096?.tags?.includes('officialName:p200_96'))
  assert.equal(p100096?.defaultBounds.x, 112)
  assert.ok(temperature?.thumbnailUrl?.includes('hardware-images/module_temperature_v2'))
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
