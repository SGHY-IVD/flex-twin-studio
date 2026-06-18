import assert from 'node:assert/strict'
import {
  FLEX_ACTIONS,
  FLEX_OFFICIAL_LABWARE,
  FLEX_OFFICIAL_LABWARE_ENTITY_TYPES,
  FLEX_PLACEMENT_RULES,
  FlexStaticConfigurationValidator,
  createDefaultFlexWorld,
  createFlexActionRunner,
  flexRegistry,
  getFlexOfficialLabwareDefinitionByEntityType,
} from '../src/devices/flex'
import { RuleEngine, createAction } from '../src/kernel'

const actionRunner = createFlexActionRunner(flexRegistry, new RuleEngine(FLEX_PLACEMENT_RULES))
const validator = new FlexStaticConfigurationValidator()

test('imports the modern official labware snapshot for static FLEX setup', () => {
  assert.equal(Object.keys(FLEX_OFFICIAL_LABWARE).length, 283)
  assert.ok(FLEX_OFFICIAL_LABWARE['opentrons/opentrons_flex_96_tiprack_200ul/1'])
  assert.ok(FLEX_OFFICIAL_LABWARE['opentrons/opentrons_flex_96_tiprack_adapter/1'])
  assert.ok(FLEX_OFFICIAL_LABWARE['opentrons/nest_96_wellplate_200ul_flat/5'])
  assert.ok(FLEX_OFFICIAL_LABWARE['opentrons/opentrons_tough_universal_lid/2'])
  assert.ok(FLEX_OFFICIAL_LABWARE['opentrons/schema3test_96_wellplate_360ul_flat/999'])
})

test('classifies official labware by Opentrons parameters and allowed roles', () => {
  const tiprack = FLEX_OFFICIAL_LABWARE['opentrons/opentrons_flex_96_tiprack_200ul/1']
  const adapter = FLEX_OFFICIAL_LABWARE['opentrons/opentrons_flex_96_tiprack_adapter/1']
  const lid = FLEX_OFFICIAL_LABWARE['opentrons/opentrons_tough_universal_lid/2']
  const plate = FLEX_OFFICIAL_LABWARE['opentrons/nest_96_wellplate_200ul_flat/5']

  assert.equal(tiprack.kind, 'tiprack')
  assert.equal(tiprack.category, 'tipRack')
  assert.equal(tiprack.tipLength, 58.35)
  assert.equal(adapter.kind, 'adapter')
  assert.equal(adapter.allowedRoles.includes('adapter'), true)
  assert.equal(lid.kind, 'lid')
  assert.equal(lid.allowedRoles.includes('lid'), true)
  assert.equal(plate.kind, 'labware')
  assert.equal(plate.category, 'wellPlate')
})

test('normalizes official dimensions and well summaries', () => {
  const plate = FLEX_OFFICIAL_LABWARE['opentrons/nest_96_wellplate_200ul_flat/5']
  assert.deepEqual(plate.dimensions, { x: 127.6, y: 85.4, z: 14.3 })
  assert.equal(plate.wellCount, 96)
  assert.equal(plate.firstWell?.name, 'A1')
  assert.deepEqual(plate.firstWell?.position, { x: 14.3, y: 74.2, z: 3.5 })
  assert.equal(plate.firstWell?.totalLiquidVolume, 200)
})

test('registers official labware definitions as entity types', () => {
  assert.equal(FLEX_OFFICIAL_LABWARE_ENTITY_TYPES.length, 283)
  const entityTypeId = 'official.labware.opentrons.opentrons_flex_96_tiprack_200ul.v1'
  const definition = flexRegistry.getEntityType(entityTypeId)
  assert.ok(definition)
  assert.equal(definition.kind, 'tiprack')
  assert.deepEqual(definition.defaultBounds, { x: 127.75, y: 85.75, z: 99 })
  assert.ok(definition.thumbnailUrl?.includes('opentrons_flex_96_tiprack_200ul'))
  assert.equal(definition.tags?.includes('uri:opentrons/opentrons_flex_96_tiprack_200ul/1'), true)
  assert.equal(getFlexOfficialLabwareDefinitionByEntityType(entityTypeId)?.wellCount, 96)
})

test('official labware versions reuse visual models by loadName', () => {
  const versions = Object.values(FLEX_OFFICIAL_LABWARE)
    .filter(definition => definition.loadName === 'nest_96_wellplate_200ul_flat')
    .sort((a, b) => a.version - b.version)

  assert.ok(versions.length > 1)
  versions.forEach(definition => {
    assert.match(definition.entityTypeId, new RegExp(`\\.v${definition.version}$`))
    const entityType = flexRegistry.getEntityType(definition.entityTypeId)
    assert.equal(entityType?.assetKey, 'official.labware.model.nest_96_wellplate_200ul_flat')
  })
})

test('official labware image metadata follows loadName image matching', () => {
  const plate = FLEX_OFFICIAL_LABWARE['opentrons/nest_96_wellplate_200ul_flat/5']
  const adapter = FLEX_OFFICIAL_LABWARE['opentrons/opentrons_96_deep_well_temp_mod_adapter/1']
  assert.ok(plate.imageUrls[0]?.includes('nest_96_wellplate_200ul_flat'))
  assert.ok(adapter.imageUrls[0]?.includes('opentrons_96_deep_well_temp_mod_adapter'))

  const alias = flexRegistry.getEntityType('labware.nest.96-wellplate')
  assert.ok(alias?.thumbnailUrl?.includes('nest_96_wellplate_200ul_flat'))
})

test('places official labware with static metadata preserved in entity state', () => {
  const world = actionRunner.apply(
    createDefaultFlexWorld(),
    createAction(FLEX_ACTIONS.placeEntity, {
      entityTypeId: 'official.labware.opentrons.nest_96_wellplate_200ul_flat.v5',
      anchorId: 'aa:D1',
    })
  ).world
  const placedId = world.anchors['aa:D1'].occupiedBy
  assert.ok(placedId)
  const placed = world.entities[placedId]
  assert.equal(placed.kind, 'labware')
  assert.equal(placed.state?.labwareUri, 'opentrons/nest_96_wellplate_200ul_flat/5')
  assert.equal(placed.state?.wellCount, 96)
  assert.equal(placed.state?.displayCategory, 'wellPlate')
  assert.deepEqual(placed.bounds?.size, { x: 127.6, y: 85.4, z: 14.3 })
})

test('legacy labware aliases map to official definitions during placement', () => {
  const world = actionRunner.apply(
    createDefaultFlexWorld(),
    createAction(FLEX_ACTIONS.placeEntity, {
      entityTypeId: 'labware.flex.tiprack.200',
      anchorId: 'aa:D1',
    })
  ).world
  const placedId = world.anchors['aa:D1'].occupiedBy
  assert.ok(placedId)
  const placed = world.entities[placedId]
  assert.equal(placed.kind, 'tiprack')
  assert.equal(placed.state?.labwareUri, 'opentrons/opentrons_flex_96_tiprack_200ul/1')
  assert.equal(placed.state?.tipLength, 58.35)
  assert.equal(placed.state?.wellCount, 96)
})

test('Flex static validator catches official labware state drift', () => {
  const world = actionRunner.apply(
    createDefaultFlexWorld(),
    createAction(FLEX_ACTIONS.placeEntity, {
      entityTypeId: 'official.labware.opentrons.nest_96_wellplate_200ul_flat.v5',
      anchorId: 'aa:D1',
    })
  ).world
  const placedId = world.anchors['aa:D1'].occupiedBy
  assert.ok(placedId)
  assert.deepEqual(validator.validate(world), [])

  const drifted = {
    ...world,
    entities: {
      ...world.entities,
      [placedId]: {
        ...world.entities[placedId],
        bounds: {
          center: world.entities[placedId].bounds?.center ?? { x: 0, y: 0, z: 0 },
          size: { x: 1, y: 2, z: 3 },
        },
        state: {
          ...world.entities[placedId].state,
          wellCount: 12,
        },
      },
    },
  }

  const issues = validator.validate(drifted)
  assert.equal(issues.some(issue => issue.id === `entity.${placedId}.labware-well-count-mismatch`), true)
  assert.equal(issues.some(issue => issue.id === `entity.${placedId}.labware-dimensions-mismatch`), true)
})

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
