import type { Vector3 } from '../../kernel'

export interface OfficialDeckDefinition {
  readonly otId: string
  readonly schemaVersion: number
  readonly cornerOffsetFromOrigin: readonly number[]
  readonly dimensions: readonly number[]
  readonly metadata: {
    readonly displayName: string
    readonly tags: readonly string[]
  }
  readonly robot: {
    readonly model: string
  }
  readonly locations: {
    readonly addressableAreas: readonly OfficialAddressableArea[]
    readonly cutouts: readonly OfficialCutout[]
    readonly calibrationPoints?: readonly unknown[]
    readonly legacyFixtures?: readonly unknown[]
  }
  readonly cutoutFixtures: readonly OfficialCutoutFixture[]
  readonly gripperOffsets?: Record<string, unknown>
}

export interface OfficialAddressableArea {
  readonly id: string
  readonly areaType: string
  readonly matingSurfaceUnitVector?: readonly number[]
  readonly offsetFromCutoutFixture: readonly number[]
  readonly boundingBox: OfficialBoundingBox
  readonly displayName: string
  readonly features: Record<string, unknown>
  readonly orientation: string | null
}

export interface OfficialCutout {
  readonly id: string
  readonly position: readonly number[]
  readonly displayName: string
}

export interface OfficialCutoutFixture {
  readonly id: string
  readonly expectOpentronsModuleSerialNumber: boolean
  readonly mayMountTo: readonly string[]
  readonly displayName: string
  readonly providesAddressableAreas: Record<string, readonly string[]>
  readonly fixtureGroup: OfficialFixtureGroup
  readonly height: number
}

export type OfficialFixtureGroup = Record<string, readonly OfficialFixtureGroupMember[]>

export type OfficialFixtureGroupMember = Record<string, string>

export interface OfficialBoundingBox {
  readonly xDimension: number
  readonly yDimension: number
  readonly zDimension: number
}

export function officialVectorToVector3(vector: readonly number[]): Vector3 {
  return {
    x: vector[0] ?? 0,
    y: vector[1] ?? 0,
    z: vector[2] ?? 0,
  }
}
