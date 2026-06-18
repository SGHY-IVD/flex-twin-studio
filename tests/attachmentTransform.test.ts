import assert from 'node:assert/strict'
import {
  FLEX_ACTIONS,
  FLEX_PLACEMENT_RULES,
  createDefaultFlexWorld,
  createFlexActionRunner,
  flexRegistry,
} from '../src/devices/flex'
import {
  RuleEngine,
  TransformResolver,
  createAction,
  detachEntityFromAnchor,
  moveEntityToAnchor,
  projectWorldToRender,
  removeEntityTree,
  type Anchor,
  type WorldState,
} from '../src/kernel'

const actionRunner = createFlexActionRunner(flexRegistry, new RuleEngine(FLEX_PLACEMENT_RULES))

test('stacked entities resolve through the business attachment graph', () => {
  const withModule = replaceAnchorOccupant(createDefaultFlexWorld(), 'cutout:D1', 'module.temperature.v2')
  const moduleId = withModule.anchors['cutout:D1'].occupiedBy
  assert.ok(moduleId)

  const withLabware = actionRunner.apply(
    withModule,
    createAction(FLEX_ACTIONS.placeEntity, {
      entityTypeId: 'labware.nest.96-wellplate',
      anchorId: 'aa:temperatureModuleV2D1',
    })
  ).world
  const labwareId = withLabware.anchors['aa:temperatureModuleV2D1'].occupiedBy
  assert.ok(labwareId)
  assert.equal(withLabware.entities[labwareId].parentId, moduleId)
  assert.equal(withLabware.entities[labwareId].anchorId, 'aa:temperatureModuleV2D1')
  assert.deepEqual(withLabware.entities[labwareId].transform?.position, { x: 0, y: 0, z: 0 })

  const transforms = new TransformResolver(withLabware)
  assert.deepEqual(transforms.resolveEntityWorldTransform(moduleId).position, { x: 0, y: 0, z: 0 })
  assert.deepEqual(transforms.resolveAnchorWorldTransform('aa:temperatureModuleV2D1').position, { x: 0, y: 0, z: 9 })
  assert.deepEqual(transforms.resolveEntityWorldTransform(labwareId).position, { x: 0, y: 0, z: 9 })

  const render = projectWorldToRender(withLabware, flexRegistry)
  assert.equal(render.entities[`render:${labwareId}`].parentId, `render:${moduleId}`)
  assert.equal(render.entities[`render:${labwareId}`].transform.frame, 'local-mm')
  assert.deepEqual(render.entities[`render:${labwareId}`].transform.position, { x: 0, y: 0, z: 9 })
})

test('moving an entity between anchors clears old occupancy and preserves render parent projection', () => {
  const placed = actionRunner.apply(
    createDefaultFlexWorld(),
    createAction(FLEX_ACTIONS.placeEntity, {
      entityTypeId: 'labware.nest.96-wellplate',
      anchorId: 'aa:D1',
    })
  ).world
  const labwareId = placed.anchors['aa:D1'].occupiedBy
  assert.ok(labwareId)

  const moved = moveEntityToAnchor(placed, labwareId, 'aa:D2')
  assert.equal(moved.anchors['aa:D1'].occupiedBy, undefined)
  assert.equal(moved.anchors['aa:D2'].occupiedBy, labwareId)
  assert.equal(moved.entities[labwareId].anchorId, 'aa:D2')

  const transforms = new TransformResolver(moved)
  assert.deepEqual(transforms.resolveEntityWorldTransform(labwareId).position, { x: 164, y: 0, z: 0 })

  const render = projectWorldToRender(moved, flexRegistry)
  assert.equal(render.entities[`render:${labwareId}`].parentId, 'render:fixture:D2:singleCenterSlot')
  assert.equal(render.entities[`render:${labwareId}`].transform.frame, 'local-mm')
  assert.deepEqual(render.entities[`render:${labwareId}`].transform.position, { x: 0, y: 0, z: 0 })
})

test('detaching from an anchor preserves the current absolute world transform', () => {
  const placed = actionRunner.apply(
    createDefaultFlexWorld(),
    createAction(FLEX_ACTIONS.placeEntity, {
      entityTypeId: 'labware.nest.96-wellplate',
      anchorId: 'aa:D2',
    })
  ).world
  const labwareId = placed.anchors['aa:D2'].occupiedBy
  assert.ok(labwareId)

  const detached = detachEntityFromAnchor(placed, labwareId)
  assert.equal(detached.anchors['aa:D2'].occupiedBy, undefined)
  assert.equal(detached.entities[labwareId].parentId, undefined)
  assert.equal(detached.entities[labwareId].anchorId, undefined)
  assert.deepEqual(detached.entities[labwareId].transform?.position, { x: 164, y: 0, z: 0 })
})

test('removing a parent entity removes entities attached to its owned anchors', () => {
  const withModule = replaceAnchorOccupant(createDefaultFlexWorld(), 'cutout:D1', 'module.temperature.v2')
  const moduleId = withModule.anchors['cutout:D1'].occupiedBy
  assert.ok(moduleId)
  const withLabware = actionRunner.apply(
    withModule,
    createAction(FLEX_ACTIONS.placeEntity, {
      entityTypeId: 'labware.nest.96-wellplate',
      anchorId: 'aa:temperatureModuleV2D1',
    })
  ).world
  const labwareId = withLabware.anchors['aa:temperatureModuleV2D1'].occupiedBy
  assert.ok(labwareId)

  const removed = removeEntityTree(withLabware, moduleId)
  assert.equal(removed.entities[moduleId], undefined)
  assert.equal(removed.entities[labwareId], undefined)
  assert.equal(removed.anchors['aa:temperatureModuleV2D1'], undefined)
  assert.equal(removed.anchors['cutout:D1'].occupiedBy, undefined)
})

test('attachment cycle detection rejects binding a parent to a child anchor', () => {
  const world = withMockChildAnchor(createDefaultFlexWorld())
  assert.throws(
    () => moveEntityToAnchor(world, 'pipette-left', 'mock:pipette-left:child'),
    /cycle/
  )
})

function withMockChildAnchor(world: WorldState): WorldState {
  const anchor: Anchor = {
    id: 'mock:pipette-left:child',
    ownerId: 'pipette-left',
    kind: 'tool-socket',
    label: 'Mock child socket',
    accepts: ['tool'],
    transform: {
      frame: 'local-mm',
      position: { x: 0, y: 0, z: 10 },
    },
  }
  return {
    ...world,
    anchors: {
      ...world.anchors,
      [anchor.id]: anchor,
    },
  }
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
