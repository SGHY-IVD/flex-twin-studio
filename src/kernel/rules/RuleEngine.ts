import type { Entity, EntityKind, PlacementRule, RuleResult, WorldState } from '../contracts'

export class RuleEngine {
  private readonly rules: readonly PlacementRule[]

  constructor(rules: readonly PlacementRule[]) {
    this.rules = rules
  }

  canPlace(world: WorldState, entity: Entity, anchorId: string): RuleResult {
    const anchor = world.anchors[anchorId]
    if (anchor == null) {
      return { ok: false, reason: 'Anchor does not exist.', severity: 'error' }
    }
    if (anchor.occupiedBy != null) {
      return { ok: false, reason: `${anchor.label} is already occupied.`, severity: 'error' }
    }
    if (!anchor.accepts.includes(entity.kind)) {
      return {
        ok: false,
        reason: `${entity.kind} cannot be placed on ${anchor.kind}.`,
        severity: 'error',
      }
    }

    for (const rule of this.rules) {
      if (rule.acceptsKind !== entity.kind) continue
      const result = rule.evaluate(world, anchorId, entity)
      if (!result.ok) return result
    }
    return { ok: true }
  }

  getAcceptedKinds(world: WorldState, anchorId: string): readonly EntityKind[] {
    return world.anchors[anchorId]?.accepts ?? []
  }
}

export function makeKindPlacementRule(
  id: string,
  label: string,
  acceptsKind: EntityKind,
  evaluate: PlacementRule['evaluate']
): PlacementRule {
  return { id, label, acceptsKind, evaluate }
}
