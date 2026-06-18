import type { CapabilityKind, EntityKind } from './entity'
import type { Vector3 } from './geometry'

export interface EntityTypeDefinition {
  readonly id: string
  readonly kind: EntityKind
  readonly label: string
  readonly category: string
  readonly assetKey?: string
  readonly defaultBounds: Vector3
  readonly defaultColor: string
  readonly thumbnailUrl?: string
  readonly capabilities: readonly CapabilityKind[]
  readonly tags?: readonly string[]
}

export interface DevicePackage {
  readonly id: string
  readonly label: string
  readonly entityTypes: readonly EntityTypeDefinition[]
  readonly defaultWorldFactoryId: string
}

export interface AssetDefinition {
  readonly key: string
  readonly label: string
  readonly uri?: string
  readonly rootNodeName?: string
  readonly transform?: {
    readonly position?: Vector3
    readonly rotation?: Vector3 & { readonly order?: 'XYZ' | 'YXZ' | 'ZXY' | 'ZYX' | 'YZX' | 'XZY' }
    readonly scale?: Vector3
  }
  readonly fallback: {
    readonly kind: 'box' | 'cylinder' | 'cone'
    readonly size?: Vector3
    readonly radius?: number
    readonly height?: number
    readonly color: string
  }
}
