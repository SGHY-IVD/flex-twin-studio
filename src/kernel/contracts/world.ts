import type { Anchor, Entity, EntityId } from './entity'

export type WorldMode = 'configure' | 'ready' | 'running' | 'paused' | 'error'

export interface WorldState {
  readonly schemaVersion: 1
  readonly id: string
  readonly label: string
  readonly mode: WorldMode
  readonly activeDeviceId: EntityId
  readonly entities: Record<EntityId, Entity>
  readonly anchors: Record<string, Anchor>
  readonly selection?: {
    readonly selectedEntityId?: EntityId
    readonly hoveredEntityId?: EntityId
  }
}

export interface WorldPatch {
  readonly entities?: Record<EntityId, Entity | null>
  readonly anchors?: Record<string, Anchor | null>
  readonly mode?: WorldMode
  readonly selection?: WorldState['selection']
}
