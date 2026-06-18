import type { Bounds, Transform } from './geometry'

export type EntityId = string
export type EntityKind =
  | 'device'
  | 'deck-fixture'
  | 'deck-slot'
  | 'module'
  | 'adapter'
  | 'labware'
  | 'tiprack'
  | 'lid'
  | 'tool'
  | 'gripper'
  | 'screen'
  | 'room'
  | 'avatar'
  | 'marker'

export type CapabilityKind =
  | 'mountable'
  | 'stackable'
  | 'placeable'
  | 'grippable'
  | 'openable'
  | 'screen-interactive'
  | 'liquid-container'
  | 'temperature-controllable'
  | 'shaker'
  | 'magnet'
  | 'animated-part'

export interface Entity {
  readonly id: EntityId
  readonly kind: EntityKind
  readonly typeId: string
  readonly label: string
  readonly enabled: boolean
  readonly locked?: boolean
  readonly parentId?: EntityId
  readonly anchorId?: string
  readonly transform?: Transform
  readonly bounds?: Bounds
  readonly state?: Record<string, unknown>
  readonly capabilities: readonly EntityCapability[]
  readonly assetKey?: string
}

export interface EntityCapability {
  readonly kind: CapabilityKind
  readonly data?: Record<string, unknown>
}

export interface Anchor {
  readonly id: string
  readonly ownerId: EntityId
  readonly kind:
    | 'deck-slot'
    | 'cutout'
    | 'addressable-area'
    | 'hardware-mount'
    | 'stack-top'
    | 'tool-socket'
    | 'grip-point'
    | 'screen-surface'
    | 'world'
  readonly label: string
  readonly transform: Transform
  readonly bounds?: Bounds
  readonly accepts: readonly EntityKind[]
  readonly occupiedBy?: EntityId
}
