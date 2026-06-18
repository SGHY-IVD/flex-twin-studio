import type { Vector3 } from '../../kernel'

export interface OfficialLabwareDefinition {
  readonly ordering: readonly (readonly string[])[]
  readonly brand: {
    readonly brand: string
    readonly brandId?: readonly string[]
    readonly links?: readonly string[]
  }
  readonly metadata: {
    readonly displayName: string
    readonly displayCategory: string
    readonly displayVolumeUnits: string
    readonly tags?: readonly string[]
  }
  readonly dimensions?: {
    readonly xDimension: number
    readonly yDimension: number
    readonly zDimension: number
  }
  readonly extents?: {
    readonly total: {
      readonly backLeftBottom: Vector3
      readonly frontRightTop: Vector3
    }
  }
  readonly wells: Record<string, OfficialWellDefinition>
  readonly groups?: readonly unknown[]
  readonly parameters: {
    readonly format: string
    readonly quirks?: readonly string[]
    readonly isTiprack: boolean
    readonly isMagneticModuleCompatible?: boolean
    readonly isDeckSlotCompatible?: boolean
    readonly loadName: string
    readonly tipLength?: number
  }
  readonly namespace: string
  readonly version: number
  readonly schemaVersion: number
  readonly allowedRoles?: readonly string[]
  readonly cornerOffsetFromSlot?: Vector3
  readonly stackingOffsetWithLabware?: Record<string, Vector3>
  readonly stackingOffsetWithModule?: Record<string, Vector3>
  readonly compatibleParentLabware?: readonly string[]
  readonly stackLimit?: number
  readonly gripForce?: number
  readonly gripHeightFromLabwareBottom?: number
  readonly gripHeightFromLabwareOrigin?: number
}

export interface OfficialWellDefinition {
  readonly depth: number
  readonly shape: string
  readonly diameter?: number
  readonly xDimension?: number
  readonly yDimension?: number
  readonly totalLiquidVolume: number
  readonly x: number
  readonly y: number
  readonly z: number
  readonly geometryDefinitionId?: string
}
