import type { EntityId } from './entity'
import type { Transform, Vector3 } from './geometry'
import type { MaterialAppearance } from './material'

export type RenderEntityId = string

export interface RenderSnapshot {
  readonly schemaVersion: 1
  readonly entities: Record<RenderEntityId, RenderEntity>
  readonly rootEntityIds: readonly RenderEntityId[]
}

export interface RenderEntity {
  readonly id: RenderEntityId
  readonly sourceEntityId?: EntityId
  readonly parentId?: RenderEntityId
  readonly kind: 'mesh' | 'primitive' | 'group' | 'light' | 'interaction-proxy'
  readonly transform: Transform
  readonly visualOffset?: Vector3
  readonly renderable?: Renderable
  readonly material?: Material
  readonly selectable?: {
    readonly enabled: boolean
    readonly targetId: string
    readonly label: string
  }
}

export type Renderable =
  | { readonly kind: 'asset'; readonly assetKey: string; readonly fallback?: PrimitiveRenderable }
  | { readonly kind: 'asset-error'; readonly assetKey?: string; readonly reason: AssetRenderErrorReason; readonly fallback: PrimitiveRenderable }
  | PrimitiveRenderable

export type AssetRenderErrorReason =
  | 'asset-key-missing'
  | 'asset-registration-missing'
  | 'asset-uri-missing'
  | 'asset-load-failed'
  | 'asset-root-node-missing'

export type PrimitiveRenderable =
  | { readonly kind: 'box'; readonly size: Vector3 }
  | { readonly kind: 'cylinder'; readonly radius: number; readonly height: number }
  | { readonly kind: 'cone'; readonly radius: number; readonly height: number }

export interface Material extends MaterialAppearance {
  readonly color: string
  readonly edgeColor?: string
  readonly edgeOpacity?: number
}
