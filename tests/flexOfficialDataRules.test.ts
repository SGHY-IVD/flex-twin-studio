import assert from 'node:assert/strict'
import {
  FLEX_ADDRESSABLE_AREAS,
  FLEX_DECK_FIXTURES,
  FLEX_OFFICIAL_DECK_DATA,
  FlexStaticConfigurationValidator,
  createDefaultFlexWorld,
  flexRegistry,
  getAddressableAreaAcceptedKinds,
  getFlexDeckFixtureTypeId,
} from '../src/devices/flex'

test('imports the official OT-3 standard deck data snapshot', () => {
  assert.equal(FLEX_OFFICIAL_DECK_DATA.cutoutIds.length, 12)
  assert.equal(Object.keys(FLEX_ADDRESSABLE_AREAS).length, 71)
  assert.equal(Object.keys(FLEX_DECK_FIXTURES).length, 21)
  assert.equal(FLEX_OFFICIAL_DECK_DATA.deck.otId, 'ot3_standard')
  assert.equal(FLEX_OFFICIAL_DECK_DATA.deck.robotType, 'OT-3 Standard')
})

test('registers every official cutout fixture as an entity type', () => {
  Object.values(FLEX_DECK_FIXTURES).forEach(fixture => {
    const definition = flexRegistry.getEntityType(getFlexDeckFixtureTypeId(fixture.id))
    assert.ok(definition, `${fixture.id} should have an entity type`)
    assert.equal(definition.label, fixture.label)
    assert.deepEqual(definition.defaultBounds, {
      x: definition.defaultBounds.x,
      y: definition.defaultBounds.y,
      z: Math.max(fixture.height, 8),
    })
    assert.ok(definition.tags?.includes('cutout-fixture'))
    assert.ok(definition.tags?.includes(`fixture:${fixture.id}`))
  })
})

test('default world derives cutout fixtures and addressable areas from official data', () => {
  const world = createDefaultFlexWorld()
  Object.values(FLEX_DECK_FIXTURES.singleLeftSlot.providesAddressableAreas).flat()
    .forEach(areaId => {
      assert.ok(world.anchors[`aa:${areaId}`], `${areaId} should exist in default left column fixtures`)
    })
  Object.values(FLEX_DECK_FIXTURES.singleCenterSlot.providesAddressableAreas).flat()
    .forEach(areaId => {
      assert.ok(world.anchors[`aa:${areaId}`], `${areaId} should exist in default center column fixtures`)
    })
  Object.values(FLEX_DECK_FIXTURES.singleRightSlot.providesAddressableAreas).flat()
    .forEach(areaId => {
      assert.ok(world.anchors[`aa:${areaId}`], `${areaId} should exist in default right column fixtures`)
    })
})

test('addressable area accepted kinds follow official area types', () => {
  assert.deepEqual(getAddressableAreaAcceptedKinds('slot'), ['adapter', 'labware', 'tiprack'])
  assert.deepEqual(getAddressableAreaAcceptedKinds('stagingSlot'), ['adapter', 'labware', 'tiprack'])
  assert.deepEqual(getAddressableAreaAcceptedKinds('temperatureModule'), ['adapter', 'labware', 'tiprack'])
  assert.deepEqual(getAddressableAreaAcceptedKinds('movableTrash'), [])
  assert.deepEqual(getAddressableAreaAcceptedKinds('wasteChute'), [])
  assert.deepEqual(getAddressableAreaAcceptedKinds('lidDock'), ['lid'])
})

test('official utility and lid dock addressable areas are classified conservatively', () => {
  assert.equal(FLEX_ADDRESSABLE_AREAS.movableTrashD1.areaType, 'movableTrash')
  assert.deepEqual(getAddressableAreaAcceptedKinds(FLEX_ADDRESSABLE_AREAS.movableTrashD1.areaType), [])
  assert.equal(FLEX_ADDRESSABLE_AREAS['1ChannelWasteChute'].areaType, 'wasteChute')
  assert.deepEqual(getAddressableAreaAcceptedKinds(FLEX_ADDRESSABLE_AREAS['1ChannelWasteChute'].areaType), [])
  assert.equal(FLEX_ADDRESSABLE_AREAS.absorbanceReaderV1LidDockD4.areaType, 'lidDock')
  assert.deepEqual(getAddressableAreaAcceptedKinds(FLEX_ADDRESSABLE_AREAS.absorbanceReaderV1LidDockD4.areaType), ['lid'])
})

test('Flex static validator catches fixture state and addressable area mismatches', () => {
  const validator = new FlexStaticConfigurationValidator()
  const world = createDefaultFlexWorld()
  assert.deepEqual(validator.validate(world), [])

  const fixtureId = world.anchors['cutout:D1'].occupiedBy
  assert.ok(fixtureId)
  const badStateWorld = {
    ...world,
    entities: {
      ...world.entities,
      [fixtureId]: {
        ...world.entities[fixtureId],
        state: {
          ...world.entities[fixtureId].state,
          cutoutId: 'cutoutA1',
          providesAddressableAreas: ['D1', 'missingArea'],
        },
      },
    },
  }
  const stateIssues = validator.validate(badStateWorld)
  assert.equal(stateIssues.some(issue => issue.id === `entity.${fixtureId}.fixture-cutout-mismatch`), true)
  assert.equal(
    stateIssues.some(issue => issue.id === `entity.${fixtureId}.fixture-addressable-area-list-mismatch`),
    true
  )

  const badOwnerWorld = {
    ...world,
    anchors: {
      ...world.anchors,
      'aa:D1': {
        ...world.anchors['aa:D1'],
        ownerId: 'fixture:A1:singleLeftSlot',
      },
    },
  }
  const ownerIssues = validator.validate(badOwnerWorld)
  assert.equal(ownerIssues.some(issue => issue.id === 'anchor.aa:D1.fixture-owner-mismatch'), true)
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
