import type { Entity, EntityKind } from './entity'
import type { WorldState } from './world'

export interface PlacementRequest {
  readonly entityTypeId: string
  readonly anchorId: string
}

export interface RuleResult {
  readonly ok: boolean
  readonly reason?: string
  readonly severity?: 'info' | 'warning' | 'error'
}

export interface PlacementRule {
  readonly id: string
  readonly label: string
  readonly acceptsKind: EntityKind
  evaluate(world: WorldState, anchorId: string, entity: Entity): RuleResult
}

export interface ValidationIssue {
  readonly id: string
  readonly severity: 'info' | 'warning' | 'error'
  readonly title: string
  readonly detail?: string
  readonly entityId?: string
  readonly anchorId?: string
}
