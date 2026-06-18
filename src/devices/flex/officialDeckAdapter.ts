import type { Bounds, Vector3 } from '../../kernel'
import ot3StandardDeck from '../../../shared-data/deck/definitions/5/ot3_standard.json'
import type {
  OfficialAddressableArea,
  OfficialCutoutFixture,
  OfficialDeckDefinition,
  OfficialFixtureGroup,
} from './officialDeckTypes'
import { officialVectorToVector3 } from './officialDeckTypes'

export type FlexCutoutId = `cutout${string}`
export type FlexAddressableAreaName = string
export type FlexDeckFixtureId = string

export interface FlexAddressableAreaDefinition {
  readonly id: FlexAddressableAreaName
  readonly areaType: string
  readonly label: string
  readonly offsetFromCutoutFixture: Vector3
  readonly bounds: Bounds
  readonly orientation: string | null
  readonly features: Record<string, unknown>
  readonly source: 'opentrons-shared-data'
}

export interface FlexDeckFixtureDefinition {
  readonly id: FlexDeckFixtureId
  readonly label: string
  readonly columnKind: FlexFixtureColumnKind
  readonly assetKey?: string
  readonly mayMountTo: readonly FlexCutoutId[]
  readonly height: number
  readonly providesAddressableAreas: Partial<Record<FlexCutoutId, readonly FlexAddressableAreaName[]>>
  readonly fixtureGroup: OfficialFixtureGroup
  readonly expectOpentronsModuleSerialNumber: boolean
  readonly source: 'opentrons-shared-data'
}

export type FlexFixtureColumnKind =
  | 'left'
  | 'center'
  | 'right'
  | 'right-expansion'
  | 'module'
  | 'multi-cutout'
  | 'utility'
  | 'unknown'

export interface FlexOfficialDeckData {
  readonly deck: {
    readonly otId: string
    readonly schemaVersion: number
    readonly robotType: string
    readonly cornerOffsetFromRobotOrigin: Vector3
    readonly robotOriginInDeckFrame: Vector3
    readonly dimensions: Vector3
    readonly cutoutPositions: Record<FlexCutoutId, Vector3>
  }
  readonly cutoutIds: readonly FlexCutoutId[]
  readonly addressableAreas: Record<FlexAddressableAreaName, FlexAddressableAreaDefinition>
  readonly cutoutFixtures: Record<FlexDeckFixtureId, FlexDeckFixtureDefinition>
}

export const OT3_STANDARD_DECK_DEFINITION = ot3StandardDeck as unknown as OfficialDeckDefinition

export const FLEX_OFFICIAL_DECK_DATA = createFlexOfficialDeckData(OT3_STANDARD_DECK_DEFINITION)

export function createFlexOfficialDeckData(deck: OfficialDeckDefinition): FlexOfficialDeckData {
  const cutoutPositions = Object.fromEntries(
    deck.locations.cutouts.map(cutout => [
      cutout.id as FlexCutoutId,
      officialVectorToVector3(cutout.position),
    ])
  ) as Record<FlexCutoutId, Vector3>
  const addressableAreas = Object.fromEntries(
    deck.locations.addressableAreas.map(area => [
      area.id,
      mapAddressableArea(area),
    ])
  ) as Record<FlexAddressableAreaName, FlexAddressableAreaDefinition>
  const cutoutFixtures = Object.fromEntries(
    deck.cutoutFixtures.map(fixture => [
      fixture.id,
      mapCutoutFixture(fixture),
    ])
  ) as Record<FlexDeckFixtureId, FlexDeckFixtureDefinition>

  return {
    deck: {
      otId: deck.otId,
      schemaVersion: deck.schemaVersion,
      robotType: deck.robot.model,
      cornerOffsetFromRobotOrigin: officialVectorToVector3(deck.cornerOffsetFromOrigin),
      robotOriginInDeckFrame: {
        x: -deck.cornerOffsetFromOrigin[0],
        y: -deck.cornerOffsetFromOrigin[1],
        z: -deck.cornerOffsetFromOrigin[2],
      },
      dimensions: officialVectorToVector3(deck.dimensions),
      cutoutPositions,
    },
    cutoutIds: deck.locations.cutouts.map(cutout => cutout.id as FlexCutoutId),
    addressableAreas,
    cutoutFixtures,
  }
}

export function getDefaultFixtureIdForOfficialCutout(cutoutId: FlexCutoutId): FlexDeckFixtureId {
  if (cutoutId.endsWith('1')) return 'singleLeftSlot'
  if (cutoutId.endsWith('2')) return 'singleCenterSlot'
  return 'singleRightSlot'
}

export function getFixtureAssetKey(fixtureId: FlexDeckFixtureId): string | undefined {
  switch (fixtureId) {
    case 'singleLeftSlot':
      return 'flex.deck.tile.col1'
    case 'singleCenterSlot':
      return 'flex.deck.tile.col2'
    case 'singleRightSlot':
      return 'flex.deck.tile.col3'
    case 'stagingAreaRightSlot':
      return 'flex.deck.staging-area-right'
    default:
      return undefined
  }
}

export function getFixtureFallbackSize(fixture: Pick<FlexDeckFixtureDefinition, 'id' | 'height' | 'providesAddressableAreas'>): Vector3 {
  const areaIds = Object.values(fixture.providesAddressableAreas)
    .flat()
    .filter((areaId): areaId is string => areaId != null)
  const hasColumn4Area = areaIds.some(areaId => /[A-D]4$/.test(areaId))
  const hasWasteChute = fixture.id.includes('WasteChute')
  const hasTrash = fixture.id === 'trashBinAdapter'
  if (hasWasteChute) return { x: 292, y: 100, z: Math.max(fixture.height, 16) }
  if (hasTrash) return { x: 225, y: 86, z: Math.max(fixture.height, 16) }
  return {
    x: hasColumn4Area ? 292 : 128,
    y: 86,
    z: Math.max(fixture.height, 8),
  }
}

export function getFixtureDefaultColor(fixture: Pick<FlexDeckFixtureDefinition, 'id' | 'columnKind'>): string {
  if (fixture.id === 'singleLeftSlot') return '#5f6f82'
  if (fixture.id === 'singleCenterSlot') return '#64748b'
  if (fixture.id === 'singleRightSlot') return '#536579'
  if (fixture.id === 'stagingAreaRightSlot') return '#7c4a24'
  if (fixture.id.includes('temperature')) return '#6d5dfc'
  if (fixture.id.includes('heaterShaker')) return '#485b73'
  if (fixture.id.includes('magneticBlock')) return '#41546b'
  if (fixture.id.includes('thermocycler')) return '#9a5f8f'
  if (fixture.id.includes('absorbanceReader')) return '#334155'
  if (fixture.id.includes('flexStacker')) return '#7c3aed'
  if (fixture.id.includes('WasteChute') || fixture.id.includes('trash')) return '#1f2937'
  if (fixture.id.includes('vacuumModule')) return '#0369a1'
  return fixture.columnKind === 'module' ? '#52637a' : '#66758a'
}

export function getFixtureColumnKind(fixture: Pick<OfficialCutoutFixture, 'id' | 'mayMountTo' | 'fixtureGroup'>): FlexFixtureColumnKind {
  if (Object.keys(fixture.fixtureGroup).length > 0) return 'multi-cutout'
  if (fixture.id === 'singleLeftSlot') return 'left'
  if (fixture.id === 'singleCenterSlot') return 'center'
  if (fixture.id === 'singleRightSlot') return 'right'
  if (fixture.id === 'stagingAreaRightSlot') return 'right-expansion'
  if (fixture.id.includes('Module') || fixture.id.includes('magneticBlock') || fixture.id.includes('absorbanceReader')) return 'module'
  if (fixture.id.includes('trash') || fixture.id.includes('WasteChute')) return 'utility'
  if (fixture.mayMountTo.every(cutoutId => cutoutId.endsWith('3'))) return 'right-expansion'
  return 'unknown'
}

export function getAddressableAreaProxyBoundsFromBoundingBox(area: Pick<OfficialAddressableArea, 'boundingBox'>): Bounds {
  const size = {
    x: Math.max(area.boundingBox.xDimension, 3),
    y: Math.max(area.boundingBox.yDimension, 3),
    z: Math.max(area.boundingBox.zDimension, 3),
  }
  return {
    center: {
      x: size.x / 2,
      y: size.y / 2,
      z: Math.max(size.z / 2, 6),
    },
    size,
  }
}

function mapAddressableArea(area: OfficialAddressableArea): FlexAddressableAreaDefinition {
  return {
    id: area.id,
    areaType: area.areaType,
    label: area.displayName,
    offsetFromCutoutFixture: officialVectorToVector3(area.offsetFromCutoutFixture),
    bounds: getAddressableAreaProxyBoundsFromBoundingBox(area),
    orientation: area.orientation,
    features: area.features,
    source: 'opentrons-shared-data',
  }
}

function mapCutoutFixture(fixture: OfficialCutoutFixture): FlexDeckFixtureDefinition {
  return {
    id: fixture.id,
    label: fixture.displayName,
    columnKind: getFixtureColumnKind(fixture),
    assetKey: getFixtureAssetKey(fixture.id),
    mayMountTo: fixture.mayMountTo as readonly FlexCutoutId[],
    height: fixture.height,
    providesAddressableAreas: fixture.providesAddressableAreas as Partial<Record<FlexCutoutId, readonly FlexAddressableAreaName[]>>,
    fixtureGroup: fixture.fixtureGroup,
    expectOpentronsModuleSerialNumber: fixture.expectOpentronsModuleSerialNumber,
    source: 'opentrons-shared-data',
  }
}
