import type { Vector3 } from './geometry'
import type { SurfaceRegionRole } from './interaction'

export type MaterialTokenId = string
export type TextureKey = string

export type MaterialFamily =
  | 'paint'
  | 'plastic'
  | 'rubber'
  | 'metal'
  | 'glass'
  | 'emissive'
  | 'liquid'
  | 'ceramic'
  | 'label'
  | 'interaction-overlay'
  | 'debug'
  | 'unknown'

export type MaterialSemanticKind =
  | 'visual'
  | 'interactive-surface'
  | 'state-surface'
  | 'render-only'

export type AlphaMode = 'opaque' | 'blend' | 'mask'

export interface MaterialAppearance {
  readonly color?: string
  readonly opacity?: number
  readonly alphaMode?: AlphaMode
  readonly roughness?: number
  readonly metalness?: number
  readonly emissiveColor?: string
  readonly emissiveIntensity?: number
  readonly clearcoat?: number
  readonly clearcoatRoughness?: number
  readonly transmission?: number
  readonly ior?: number
  readonly thickness?: number
  readonly doubleSided?: boolean
  readonly normalScale?: Vector3
  readonly mapKey?: TextureKey
  readonly normalMapKey?: TextureKey
  readonly roughnessMapKey?: TextureKey
  readonly metalnessMapKey?: TextureKey
  readonly emissiveMapKey?: TextureKey
}

export interface MaterialToken {
  readonly id: MaterialTokenId
  readonly label: string
  readonly family: MaterialFamily
  readonly semanticKind: MaterialSemanticKind
  readonly appearance: MaterialAppearance
  readonly surfaceRole?: SurfaceRegionRole
  readonly regionId?: string
  readonly tags?: readonly string[]
}

export interface AssetMaterialBinding {
  readonly materialName: string
  readonly tokenId: MaterialTokenId
  readonly source: 'asset-material-name' | 'device-package' | 'renderer-default'
}

export interface MaterialCatalog {
  readonly id: string
  readonly label: string
  readonly tokens: Readonly<Record<MaterialTokenId, MaterialToken>>
  readonly bindings: readonly AssetMaterialBinding[]
}

export type MaterialOverrideTarget =
  | { readonly kind: 'entity'; readonly entityId: string }
  | { readonly kind: 'asset-material'; readonly entityId?: string; readonly materialName: string }
  | { readonly kind: 'surface-region'; readonly entityId?: string; readonly regionId: string }

export interface MaterialOverride {
  readonly id: string
  readonly target: MaterialOverrideTarget
  readonly tokenId?: MaterialTokenId
  readonly appearance?: MaterialAppearance
  readonly reason?: 'theme' | 'state' | 'interaction' | 'debug' | 'calibration'
}

export interface MaterialResolutionInput {
  readonly materialName?: string
  readonly entityTypeId?: string
  readonly entityId?: string
  readonly regionRole?: SurfaceRegionRole
  readonly regionId?: string
}

export interface MaterialResolution {
  readonly token?: MaterialToken
  readonly appearance: MaterialAppearance
  readonly surfaceRole?: SurfaceRegionRole
  readonly regionId?: string
  readonly source: 'catalog' | 'override' | 'fallback'
}
