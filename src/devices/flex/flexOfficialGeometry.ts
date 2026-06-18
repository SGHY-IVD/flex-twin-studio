import type { Anchor, Bounds, Vector3 } from '../../kernel'
import {
  FLEX_OFFICIAL_DECK_DATA,
  getDefaultFixtureIdForOfficialCutout,
  type FlexAddressableAreaDefinition,
  type FlexAddressableAreaName,
  type FlexCutoutId,
  type FlexDeckFixtureDefinition,
  type FlexDeckFixtureId,
} from './officialDeckAdapter'

export type {
  FlexAddressableAreaDefinition,
  FlexAddressableAreaName,
  FlexCutoutId,
  FlexDeckFixtureDefinition,
  FlexDeckFixtureId,
} from './officialDeckAdapter'

export type FlexRowName = 'D' | 'C' | 'B' | 'A'
export type FlexColumnName = '1' | '2' | '3' | '4'
export type FlexDeckSlotName = `${FlexRowName}${Exclude<FlexColumnName, '4'>}`
export type FlexStagingSlotName = `${FlexRowName}4`
export type FlexToolMountName = 'left' | 'right' | 'gripper'

export const FLEX_DECK_ROWS: readonly FlexRowName[] = ['D', 'C', 'B', 'A']
export const FLEX_DECK_COLUMNS: readonly Exclude<FlexColumnName, '4'>[] = ['1', '2', '3']

export const FLEX_STANDARD_SLOT_NAMES: readonly FlexDeckSlotName[] = [
  'D1',
  'D2',
  'D3',
  'C1',
  'C2',
  'C3',
  'B1',
  'B2',
  'B3',
  'A1',
  'A2',
  'A3',
]

export const FLEX_STANDARD_CUTOUT_IDS = FLEX_OFFICIAL_DECK_DATA.cutoutIds as readonly FlexCutoutId[]

export const FLEX_DECK = {
  otId: FLEX_OFFICIAL_DECK_DATA.deck.otId,
  robotType: FLEX_OFFICIAL_DECK_DATA.deck.robotType,
  cornerOffsetFromRobotOrigin: FLEX_OFFICIAL_DECK_DATA.deck.cornerOffsetFromRobotOrigin,
  robotOriginInDeckFrame: FLEX_OFFICIAL_DECK_DATA.deck.robotOriginInDeckFrame,
  dimensions: FLEX_OFFICIAL_DECK_DATA.deck.dimensions,
  slotSize: { x: 128, y: 86, z: 0 },
  slotProxySize: { x: 128, y: 86, z: 3 },
  cutoutProxySize: { x: 148, y: 98, z: 16 },
  addressableAreaProxySize: { x: 128, y: 86, z: 3 },
  slotProxyCenterFromSlotOrigin: { x: 64, y: 43, z: 6 },
  cutoutProxyCenterFromCutoutOrigin: { x: 64, y: 43, z: 8 },
  cutoutPositions: FLEX_OFFICIAL_DECK_DATA.deck.cutoutPositions,
} as const

export const FLEX_ADDRESSABLE_AREAS = FLEX_OFFICIAL_DECK_DATA.addressableAreas

export const FLEX_DECK_FIXTURES = FLEX_OFFICIAL_DECK_DATA.cutoutFixtures

export const FLEX_ROBOT = {
  extents: { x: 477.2, y: 493.8, z: 0 },
  carriageHomePosition: { x: 477.2, y: 493.8, z: 253.475 },
  mountOffsetsFromCarriageCenter: {
    left: { x: -13.5, y: -60.5, z: 255.675 },
    right: { x: 40.5, y: -60.5, z: 255.675 },
    gripper: { x: 84.55, y: -12.75, z: 93.85 },
  } satisfies Record<FlexToolMountName, Vector3>,
} as const

export const FLEX_RENDER_VIEWPORT = {
  center: {
    x: (328 + FLEX_DECK.slotSize.x) / 2,
    y: (321 + FLEX_DECK.slotSize.y) / 2,
    z: 0,
  },
} as const

export function getFlexCutoutOrigin(cutoutId: FlexCutoutId): Vector3 {
  return FLEX_DECK.cutoutPositions[cutoutId]
}

export function getFlexCutoutIdFromSlotName(slotName: FlexDeckSlotName): FlexCutoutId {
  return `cutout${slotName}` as FlexCutoutId
}

export function getDefaultFixtureIdForCutout(cutoutId: FlexCutoutId): FlexDeckFixtureId {
  return getDefaultFixtureIdForOfficialCutout(cutoutId)
}

export function getFlexFixtureDefinition(fixtureId: FlexDeckFixtureId): FlexDeckFixtureDefinition {
  return FLEX_DECK_FIXTURES[fixtureId]
}

export function getFlexDeckFixtureTypeId(fixtureId: FlexDeckFixtureId): string {
  switch (fixtureId) {
    case 'singleLeftSlot':
      return 'deck.fixture.single-left-slot'
    case 'singleCenterSlot':
      return 'deck.fixture.single-center-slot'
    case 'singleRightSlot':
      return 'deck.fixture.single-right-slot'
    case 'stagingAreaRightSlot':
      return 'deck.fixture.staging-area-right-slot'
    case 'temperatureModuleV2':
      return 'module.temperature.v2'
    case 'heaterShakerModuleV1':
      return 'module.heater-shaker.v1'
    case 'magneticBlockV1':
      return 'module.magnetic-block.v1'
    default:
      return `deck.fixture.${fixtureId}`
  }
}

export function getFlexDeckFixtureIdFromTypeId(typeId: string): FlexDeckFixtureId | null {
  switch (typeId) {
    case 'deck.fixture.single-left-slot':
      return 'singleLeftSlot'
    case 'deck.fixture.single-center-slot':
      return 'singleCenterSlot'
    case 'deck.fixture.single-right-slot':
      return 'singleRightSlot'
    case 'deck.fixture.staging-area-right-slot':
      return 'stagingAreaRightSlot'
    case 'module.temperature.v2':
      return 'temperatureModuleV2'
    case 'module.heater-shaker.v1':
      return 'heaterShakerModuleV1'
    case 'module.magnetic-block.v1':
      return 'magneticBlockV1'
    default:
      return typeId.startsWith('deck.fixture.') ? typeId.slice('deck.fixture.'.length) : null
  }
}

export function getFlexFixtureDefinitionForEntityType(typeId: string): FlexDeckFixtureDefinition | null {
  const fixtureId = getFlexDeckFixtureIdFromTypeId(typeId)
  return fixtureId == null ? null : FLEX_DECK_FIXTURES[fixtureId] ?? null
}

export function canFlexFixtureMountToCutout(fixtureId: FlexDeckFixtureId, cutoutId: FlexCutoutId): boolean {
  return getFlexFixtureDefinition(fixtureId).mayMountTo.includes(cutoutId)
}

export function getFlexCutoutIdFromAnchorId(anchorId: string): FlexCutoutId | null {
  if (!anchorId.startsWith('cutout:')) return null
  const slotName = anchorId.slice('cutout:'.length)
  const cutoutId = `cutout${slotName}` as FlexCutoutId
  return FLEX_STANDARD_CUTOUT_IDS.includes(cutoutId) ? cutoutId : null
}

export function getFlexAddressableAreaDefinition(addressableAreaId: FlexAddressableAreaName): FlexAddressableAreaDefinition {
  return FLEX_ADDRESSABLE_AREAS[addressableAreaId]
}

export function getFlexAddressableAreaAnchorId(addressableAreaId: FlexAddressableAreaName): string {
  return `aa:${addressableAreaId}`
}

export function getFlexCutoutAnchorId(cutoutId: FlexCutoutId): string {
  return `cutout:${cutoutId.replace('cutout', '')}`
}

export function getFlexDeckFixtureEntityId(cutoutId: FlexCutoutId, fixtureId: FlexDeckFixtureId): string {
  return `fixture:${cutoutId.replace('cutout', '')}:${fixtureId}`
}

export function getFlexCutoutProxyBounds(): Bounds {
  return {
    center: FLEX_DECK.cutoutProxyCenterFromCutoutOrigin,
    size: FLEX_DECK.cutoutProxySize,
  }
}

export function getAddressableAreaProxyBounds(): Bounds {
  return {
    center: FLEX_DECK.slotProxyCenterFromSlotOrigin,
    size: FLEX_DECK.addressableAreaProxySize,
  }
}

export function getFlexMountHomePosition(mountName: FlexToolMountName): Vector3 {
  return addVector(
    FLEX_ROBOT.carriageHomePosition,
    FLEX_ROBOT.mountOffsetsFromCarriageCenter[mountName]
  )
}

export function addVector(a: Vector3, b: Vector3): Vector3 {
  return {
    x: a.x + b.x,
    y: a.y + b.y,
    z: a.z + b.z,
  }
}

export function getAddressableAreaAcceptedKinds(areaType: string): Anchor['accepts'] {
  switch (areaType) {
    case 'slot':
    case 'stagingSlot':
    case 'temperatureModule':
    case 'heaterShaker':
    case 'magneticBlock':
    case 'thermocycler':
    case 'absorbanceReader':
    case 'vacuumModule':
      return ['adapter', 'labware', 'tiprack']
    case 'lidDock':
      return ['lid']
    default:
      return []
  }
}
