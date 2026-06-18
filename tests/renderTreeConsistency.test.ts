import assert from 'node:assert/strict'
import {
  FLEX_ACTIONS,
  FLEX_PLACEMENT_RULES,
  createDefaultFlexWorld,
  createFlexActionRunner,
  flexRegistry,
} from '../src/devices/flex'
import { RuleEngine, createAction, projectWorldToRender, type RenderSnapshot, type WorldState } from '../src/kernel'
import { InteractionPolicySystem } from '../src/app/interaction'

const ruleEngine = new RuleEngine(FLEX_PLACEMENT_RULES)
const actionRunner = createFlexActionRunner(flexRegistry, ruleEngine)
const policySystem = new InteractionPolicySystem({ registry: flexRegistry, ruleEngine })

test('every render parent exists in a default snapshot', () => {
  assertRenderParentsExist(projectWorldToRender(createDefaultFlexWorld(), flexRegistry))
})

test('render parent follows addressable area ownership for fixture and module stacks', () => {
  let world = place(
    createDefaultFlexWorld(),
    'official.labware.opentrons.nest_96_wellplate_200ul_flat.v5',
    'aa:D1'
  )
  const fixtureLabwareId = world.anchors['aa:D1'].occupiedBy
  assert.ok(fixtureLabwareId)
  let render = projectWorldToRender(world, flexRegistry)
  assert.equal(render.entities[`render:${fixtureLabwareId}`].parentId, 'render:fixture:D1:singleLeftSlot')

  world = replaceAnchorOccupant(createDefaultFlexWorld(), 'cutout:D1', 'module.temperature.v2')
  const moduleId = world.anchors['cutout:D1'].occupiedBy
  assert.ok(moduleId)
  world = place(
    world,
    'official.labware.opentrons.nest_96_wellplate_200ul_flat.v5',
    'aa:temperatureModuleV2D1'
  )
  const moduleLabwareId = world.anchors['aa:temperatureModuleV2D1'].occupiedBy
  assert.ok(moduleLabwareId)
  render = projectWorldToRender(world, flexRegistry)
  assert.equal(render.entities[`render:${moduleLabwareId}`].parentId, `render:${moduleId}`)
  assertRenderParentsExist(render)
})

test('hardware projection removes hidden consumable child subtrees', () => {
  let world = replaceAnchorOccupant(createDefaultFlexWorld(), 'cutout:D1', 'module.temperature.v2')
  const moduleId = world.anchors['cutout:D1'].occupiedBy
  assert.ok(moduleId)
  world = place(world, 'official.labware.opentrons.opentrons_96_deep_well_temp_mod_adapter.v1', 'aa:temperatureModuleV2D1')
  const adapterId = world.anchors['aa:temperatureModuleV2D1'].occupiedBy
  assert.ok(adapterId)
  world = place(world, 'official.labware.opentrons.nest_96_wellplate_2ml_deep.v5', `stack:${adapterId}`)
  const labwareId = world.anchors[`stack:${adapterId}`].occupiedBy
  assert.ok(labwareId)

  const render = projectWorldToRender(world, flexRegistry, {
    shouldShowEntity: entityId => policySystem.shouldShowEntity(world, entityId, 'hardware-setup'),
    shouldShowAnchorProxy: anchorId => policySystem.shouldShowAnchorProxy(world, anchorId, 'hardware-setup'),
  })
  assert.ok(render.entities[`render:${moduleId}`])
  assert.equal(render.entities[`render:${adapterId}`], undefined)
  assert.equal(render.entities[`render:${labwareId}`], undefined)
  assert.equal(render.entities[`render:anchor:stack:${adapterId}`], undefined)
  assertRenderParentsExist(render)
})

test('fixture replacement leaves no stale render nodes', () => {
  let world = replaceAnchorOccupant(createDefaultFlexWorld(), 'cutout:D1', 'module.temperature.v2')
  const moduleId = world.anchors['cutout:D1'].occupiedBy
  assert.ok(moduleId)
  world = place(world, 'official.labware.opentrons.nest_96_wellplate_200ul_flat.v5', 'aa:temperatureModuleV2D1')
  const labwareId = world.anchors['aa:temperatureModuleV2D1'].occupiedBy
  assert.ok(labwareId)

  world = actionRunner.apply(
    world,
    createAction(FLEX_ACTIONS.replaceEntity, {
      entityId: moduleId,
      entityTypeId: 'deck.fixture.single-left-slot',
    })
  ).world
  const render = projectWorldToRender(world, flexRegistry)
  assert.equal(render.entities[`render:${moduleId}`], undefined)
  assert.equal(render.entities[`render:${labwareId}`], undefined)
  assert.equal(render.entities['render:anchor:aa:temperatureModuleV2D1'], undefined)
  assert.ok(render.entities['render:fixture:D1:singleLeftSlot'])
  assert.ok(render.entities['render:anchor:aa:D1'])
  assertRenderParentsExist(render)
})


test('ordinary entities without a loadable asset project as asset errors, not normal primitives', () => {
  const world = createDefaultFlexWorld()
  const render = projectWorldToRender(world, flexRegistry)
  assert.equal(render.entities['render:pipette-left'].renderable?.kind, 'asset')

  const p96World = replaceAnchorOccupant(world, 'mount:left', 'flex.pipette.96.p1000')
  const p96Id = p96World.anchors['mount:left'].occupiedBy
  assert.ok(p96Id)
  const p96Render = projectWorldToRender(p96World, flexRegistry)
  const p96Renderable = p96Render.entities[`render:${p96Id}`].renderable
  assert.equal(p96Renderable?.kind, 'asset-error')
  if (p96Renderable?.kind === 'asset-error') {
    assert.equal(p96Renderable.assetKey, 'flex.tool.pipette.96')
    assert.equal(p96Renderable.reason, 'asset-uri-missing')
  }

  const missingAssetWorld = {
    ...world,
    entities: {
      ...world.entities,
      'missing-asset-entity': {
        id: 'missing-asset-entity',
        kind: 'marker' as const,
        typeId: 'unknown.type',
        label: 'Missing asset entity',
        enabled: true,
        assetKey: 'missing.asset.key',
        transform: { frame: 'device-mm' as const, position: { x: 0, y: 0, z: 0 } },
        bounds: { center: { x: 0, y: 0, z: 0 }, size: { x: 10, y: 10, z: 10 } },
        capabilities: [],
      },
    },
  }
  const missingRender = projectWorldToRender(missingAssetWorld, flexRegistry)
  const missingRenderable = missingRender.entities['render:missing-asset-entity'].renderable
  assert.equal(missingRenderable?.kind, 'asset-error')
  if (missingRenderable?.kind === 'asset-error') {
    assert.equal(missingRenderable.assetKey, 'missing.asset.key')
    assert.equal(missingRenderable.reason, 'asset-registration-missing')
  }
})

test('interaction proxies remain explicit primitives', () => {
  const render = projectWorldToRender(createDefaultFlexWorld(), flexRegistry)
  const proxy = render.entities['render:anchor:aa:A1']
  assert.equal(proxy.kind, 'interaction-proxy')
  assert.equal(proxy.renderable?.kind, 'box')
})
function assertRenderParentsExist(render: RenderSnapshot): void {
  Object.values(render.entities).forEach(entity => {
    if (entity.parentId == null) return
    assert.ok(render.entities[entity.parentId], `${entity.id} has missing parent ${entity.parentId}`)
  })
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
