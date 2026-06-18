import type { EntityId } from './entity'
import type { Transform } from './geometry'

export interface PresentationPlan {
  readonly id: string
  readonly steps: readonly PresentationStep[]
}

export type PresentationStep =
  | PlayEntityAnimationStep
  | MoveEntityStep
  | HighlightEntityStep
  | AttachAtMarkerStep
  | ShowGhostStep

export interface PlayEntityAnimationStep {
  readonly kind: 'play-entity-animation'
  readonly entityId: EntityId
  readonly clipName: string
  readonly startAtMs?: number
  readonly durationMs?: number
}

export interface MoveEntityStep {
  readonly kind: 'move-entity'
  readonly entityId: EntityId
  readonly from?: Transform
  readonly to: Transform
  readonly durationMs?: number
  readonly easing?: 'linear' | 'ease-in-out'
}

export interface HighlightEntityStep {
  readonly kind: 'highlight-entity'
  readonly entityId: EntityId
  readonly mode: 'focus' | 'valid-target' | 'invalid-target' | 'selection'
  readonly durationMs?: number
}

export interface AttachAtMarkerStep {
  readonly kind: 'attach-at-marker'
  readonly childEntityId: EntityId
  readonly parentEntityId: EntityId
  readonly markerName: string
  readonly atMs: number
}

export interface ShowGhostStep {
  readonly kind: 'show-ghost'
  readonly entityTypeId: string
  readonly transform: Transform
  readonly valid: boolean
}
