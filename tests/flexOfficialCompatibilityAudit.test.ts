import assert from 'node:assert/strict'
import {
  FLEX_ACTIONS,
  FLEX_OFFICIAL_LABWARE,
  FLEX_PLACEMENT_RULES,
  createDefaultFlexWorld,
  createFlexActionRunner,
  flexRegistry,
} from '../src/devices/flex'
import { evaluateFlexLabwareCompatibility } from '../src/devices/flex/flexLabwareCompatibility'
import { InteractionPolicySystem } from '../src/app/interaction'
import { RuleEngine, createAction, type WorldState } from '../src/kernel'

const ruleEngine = new RuleEngine(FLEX_PLACEMENT_RULES)
const actionRunner = createFlexActionRunner(flexRegistry, ruleEngine)
const policySystem = new InteractionPolicySystem({ registry: flexRegistry, ruleEngine })

test('adapter compatibility is driven by child stackingOffsetWithLabware keys', () => {
  const compatiblePlate = FLEX_OFFICIAL_LABWARE['opentrons/nest_96_wellplate_200ul_flat/5']
  const incompatiblePlate = FLEX_OFFICIAL_LABWARE['opentrons/nest_96_wellplate_2ml_deep/5']
  assert.ok(compatiblePlate.stackingOffsetWithLabware.opentrons_96_flat_bottom_adapter)
  assert.equal(incompatiblePlate.stackingOffsetWithLabware.opentrons_96_flat_bottom_adapter, undefined)

  const world = place(
    createDefaultFlexWorld(),
    'official.labware.opentrons.opentrons_96_flat_bottom_adapter.v1',
    'aa:D1'
  )
  const adapterId = world.anchors['aa:D1'].occupiedBy
  assert.ok(adapterId)
  const stackAnchorId = `stack:${adapterId}`

  assertCanPlace(world, 'official.labware.opentrons.nest_96_wellplate_200ul_flat.v5', stackAnchorId, true)
  assertCanPlace(world, 'official.labware.opentrons.nest_96_wellplate_2ml_deep.v5', stackAnchorId, false)

  const policy = policySystem.evaluate(world, { kind: 'anchor', anchorId: 'aa:D1' }, 'consumable-setup')
  assert.equal(hasPlaceable(policy, 'official.labware.opentrons.nest_96_wellplate_200ul_flat.v5'), true)
  assert.equal(hasPlaceable(policy, 'official.labware.opentrons.nest_96_wellplate_2ml_deep.v5'), false)
})

test('lid placement honors compatibleParentLabware even when a default offset exists', () => {
  const lid = FLEX_OFFICIAL_LABWARE['opentrons/opentrons_tough_pcr_auto_sealing_lid/2']
  assert.ok(lid.stackingOffsetWithLabware.default)
  assert.equal(lid.compatibleParentLabware.includes('biorad_96_wellplate_200ul_pcr'), true)
  assert.equal(lid.compatibleParentLabware.includes('nest_96_wellplate_200ul_flat'), false)

  const compatibleParent = FLEX_OFFICIAL_LABWARE['opentrons/biorad_96_wellplate_200ul_pcr/5']
  const incompatibleParent = FLEX_OFFICIAL_LABWARE['opentrons/nest_96_wellplate_200ul_flat/5']
  assert.ok(lid.stackingOffsetWithLabware[compatibleParent.loadName])
  assert.equal(lid.stackingOffsetWithLabware[incompatibleParent.loadName], undefined)
})

test('tiprack lids are only offered on compatible tiprack parents', () => {
  const tiprackLid = FLEX_OFFICIAL_LABWARE['opentrons/opentrons_flex_tiprack_lid/1']
  assert.equal(tiprackLid.compatibleParentLabware.includes('opentrons_flex_96_tiprack_200ul'), true)
  assert.equal(tiprackLid.compatibleParentLabware.includes('nest_96_wellplate_200ul_flat'), false)

  const compatibleTiprack = FLEX_OFFICIAL_LABWARE['opentrons/opentrons_flex_96_tiprack_200ul/1']
  const incompatiblePlate = FLEX_OFFICIAL_LABWARE['opentrons/nest_96_wellplate_200ul_flat/5']
  assert.ok(tiprackLid.stackingOffsetWithLabware[compatibleTiprack.loadName])
  assert.equal(tiprackLid.stackingOffsetWithLabware[incompatiblePlate.loadName], undefined)
})

test('module policy cannot use legacy aliases to bypass official compatibility', () => {
  const world = replaceAnchorOccupant(createDefaultFlexWorld(), 'cutout:D1', 'module.temperature.v2')
  assertCanPlace(world, 'official.labware.opentrons.opentrons_96_deep_well_temp_mod_adapter.v1', 'aa:temperatureModuleV2D1', true)

  const policy = policySystem.evaluate(
    world,
    { kind: 'anchor', anchorId: 'aa:temperatureModuleV2D1' },
    'consumable-setup'
  )
  assert.equal(hasPlaceable(policy, 'official.labware.opentrons.opentrons_96_deep_well_temp_mod_adapter.v1'), true)
  assert.equal(hasPlaceable(policy, 'adapter.flex.96-tiprack'), false)
})

test('module compatibility separates official recommended labware from compatible labware', () => {
  const world = replaceAnchorOccupant(createDefaultFlexWorld(), 'cutout:D1', 'module.temperature.v2')
  const recommendedAdapter = FLEX_OFFICIAL_LABWARE['opentrons/opentrons_96_deep_well_temp_mod_adapter/1']
  const compatiblePlate = FLEX_OFFICIAL_LABWARE['opentrons/nest_96_wellplate_200ul_flat/5']
  assert.ok(recommendedAdapter)
  assert.ok(compatiblePlate)

  const adapterResult = evaluateFlexLabwareCompatibility(world, 'aa:temperatureModuleV2D1', recommendedAdapter)
  const plateResult = evaluateFlexLabwareCompatibility(world, 'aa:temperatureModuleV2D1', compatiblePlate)

  assert.equal(adapterResult.compatible, true)
  assert.equal(adapterResult.recommended, true)
  assert.equal(adapterResult.source, 'opentrons-protocol-designer')
  assert.equal(plateResult.compatible, true)
  assert.equal(plateResult.recommended, false)
  assert.equal(plateResult.source, 'opentrons-protocol-designer')
})

test('interaction policy exposes recommended and compatible tiers for module candidates', () => {
  const world = replaceAnchorOccupant(createDefaultFlexWorld(), 'cutout:D1', 'module.temperature.v2')
  const policy = policySystem.evaluate(
    world,
    { kind: 'anchor', anchorId: 'aa:temperatureModuleV2D1' },
    'consumable-setup'
  )

  const recommendedAdapter = findPlaceable(policy, 'official.labware.opentrons.opentrons_96_deep_well_temp_mod_adapter.v1')
  const compatiblePlate = findPlaceable(policy, 'official.labware.opentrons.nest_96_wellplate_200ul_flat.v5')

  assert.equal(recommendedAdapter?.recommended, true)
  assert.equal(recommendedAdapter?.compatibilityTier, 'recommended')
  assert.equal(recommendedAdapter?.compatibility?.source, 'opentrons-protocol-designer')
  assert.equal(compatiblePlate?.recommended, false)
  assert.equal(compatiblePlate?.compatibilityTier, 'compatible')
  assert.equal(compatiblePlate?.compatibility?.compatible, true)
})

test('adapter policy cannot use legacy tiprack aliases when official adapter data rejects them', () => {
  const world = place(
    createDefaultFlexWorld(),
    'official.labware.opentrons.opentrons_96_flat_bottom_adapter.v1',
    'aa:D1'
  )
  const adapterId = world.anchors['aa:D1'].occupiedBy
  assert.ok(adapterId)

  const policy = policySystem.evaluate(world, { kind: 'anchor', anchorId: 'aa:D1' }, 'consumable-setup')
  assert.equal(hasPlaceable(policy, 'labware.flex.tiprack.200'), false)
})

function hasPlaceable(
  policy: ReturnType<InteractionPolicySystem['evaluate']>,
  entityTypeId: string
): boolean {
  return policy.placeableItems.some(item => item.definition.id === entityTypeId)
}

function findPlaceable(
  policy: ReturnType<InteractionPolicySystem['evaluate']>,
  entityTypeId: string
): ReturnType<InteractionPolicySystem['evaluate']>['placeableItems'][number] | undefined {
  return policy.placeableItems.find(item => item.definition.id === entityTypeId)
}

function assertCanPlace(world: WorldState, entityTypeId: string, anchorId: string, expected: boolean): void {
  const definition = flexRegistry.getEntityType(entityTypeId)
  assert.ok(definition, `${entityTypeId} should be registered`)
  const anchor = world.anchors[anchorId]
  assert.ok(anchor, `${anchorId} should exist`)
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
      state: undefined,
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
