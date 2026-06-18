import type { EntityId } from './entity'
import type { Vector3 } from './geometry'

export type ConfigurationMode = 'inspect' | 'consumable-setup' | 'hardware-setup' | 'run-locked'

export type SurfaceRegionRole =
  | 'screen'
  | 'button'
  | 'handle'
  | 'latch'
  | 'indicator'
  | 'grip-pad'
  | 'well'
  | 'placement-zone'
  | 'state-display'
  | 'visual'
  | 'unknown'

export interface InspectableSurfaceInfo {
  readonly meshName?: string
  readonly materialName?: string
  readonly materialIndex?: number
  readonly regionRole?: SurfaceRegionRole
  readonly regionId?: string
  readonly worldPoint?: Vector3
}

export interface InspectableTargetInfo {
  readonly id: string
  readonly label?: string
  readonly sourceEntityId?: string
  readonly surface?: InspectableSurfaceInfo
}

export type InteractionTarget =
  | { readonly kind: 'entity'; readonly entityId: EntityId }
  | { readonly kind: 'anchor'; readonly anchorId: string }
  | { readonly kind: 'well'; readonly labwareId: EntityId; readonly wellName: string }
  | { readonly kind: 'screen-region'; readonly screenId: EntityId; readonly regionId: string }
  | { readonly kind: 'command'; readonly commandId: string; readonly sourceId?: string }
  | { readonly kind: 'empty' }

export type PointerGesture =
  | 'hover'
  | 'primary-click'
  | 'secondary-click'
  | 'double-click'
  | 'drag-start'
  | 'drag-move'
  | 'drag-end'

export type UserIntent =
  | { readonly kind: 'hover-target'; readonly target: InteractionTarget }
  | { readonly kind: 'select-target'; readonly target: InteractionTarget }
  | { readonly kind: 'clear-selection' }
  | { readonly kind: 'open-context-hud'; readonly target: InteractionTarget }
  | { readonly kind: 'set-configuration-mode'; readonly mode: ConfigurationMode }
  | { readonly kind: 'place-entity'; readonly entityTypeId: string; readonly anchorId?: string }
  | { readonly kind: 'replace-entity'; readonly entityId: EntityId; readonly entityTypeId: string }
  | { readonly kind: 'remove-entity'; readonly entityId: EntityId }
  | { readonly kind: 'run-command'; readonly commandId: string; readonly sourceId?: string }
