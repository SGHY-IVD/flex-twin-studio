import type { Entity, EntityId, ValidationIssue, WorldState } from '../contracts'

export interface DeviceConfigurationValidatorOptions {
  readonly requireAttachedConfigEntities?: boolean
}

export class DeviceConfigurationValidator {
  validate(
    world: WorldState,
    options: DeviceConfigurationValidatorOptions = {}
  ): ValidationIssue[] {
    const issues: ValidationIssue[] = []

    if (world.entities[world.activeDeviceId] == null) {
      issues.push({
        id: 'world.active-device-missing',
        severity: 'error',
        title: 'Active device is missing',
        detail: `World activeDeviceId points to ${world.activeDeviceId}.`,
        entityId: world.activeDeviceId,
      })
    }

    Object.values(world.anchors).forEach(anchor => {
      const owner = world.entities[anchor.ownerId]
      if (owner == null) {
        issues.push({
          id: `anchor.${anchor.id}.owner-missing`,
          severity: 'error',
          title: 'Anchor owner is missing',
          detail: `${anchor.id} is owned by missing entity ${anchor.ownerId}.`,
          anchorId: anchor.id,
          entityId: anchor.ownerId,
        })
      }

      if (anchor.occupiedBy == null) return
      const occupied = world.entities[anchor.occupiedBy]
      if (occupied == null) {
        issues.push({
          id: `anchor.${anchor.id}.occupied-entity-missing`,
          severity: 'error',
          title: 'Anchor occupancy points to a missing entity',
          detail: `${anchor.id} is occupied by missing entity ${anchor.occupiedBy}.`,
          anchorId: anchor.id,
          entityId: anchor.occupiedBy,
        })
        return
      }
      if (occupied.anchorId !== anchor.id && !isSecondaryAnchorOccupancyAllowed(anchor.id, occupied)) {
        issues.push({
          id: `anchor.${anchor.id}.occupancy-mismatch`,
          severity: 'error',
          title: 'Anchor occupancy does not match entity anchor',
          detail: `${occupied.id} is listed on ${anchor.id}, but entity.anchorId is ${occupied.anchorId ?? 'empty'}.`,
          anchorId: anchor.id,
          entityId: occupied.id,
        })
      }
      if (!anchor.accepts.includes(occupied.kind)) {
        issues.push({
          id: `anchor.${anchor.id}.kind-not-accepted`,
          severity: 'error',
          title: 'Anchor does not accept occupied entity kind',
          detail: `${anchor.id} does not accept ${occupied.kind}.`,
          anchorId: anchor.id,
          entityId: occupied.id,
        })
      }
      if (!isStackRelationshipAllowed(world, anchor, occupied)) {
        issues.push({
          id: `anchor.${anchor.id}.stack-relationship-invalid`,
          severity: 'error',
          title: 'Stack relationship is not physically valid',
          detail: `${occupied.kind} cannot be stacked on ${owner?.kind ?? 'missing owner'} through ${anchor.id}.`,
          anchorId: anchor.id,
          entityId: occupied.id,
        })
      }
    })

    Object.values(world.entities).forEach(entity => {
      this.validateEntity(world, entity, options, issues)
    })

    detectAttachmentCycles(world).forEach(entityId => {
      issues.push({
        id: `entity.${entityId}.attachment-cycle`,
        severity: 'error',
        title: 'Attachment parent cycle detected',
        detail: `${entityId} participates in an attachment parent cycle.`,
        entityId,
      })
    })

    return issues
  }

  private validateEntity(
    world: WorldState,
    entity: Entity,
    options: DeviceConfigurationValidatorOptions,
    issues: ValidationIssue[]
  ): void {
    if (entity.anchorId != null) {
      const anchor = world.anchors[entity.anchorId]
      if (anchor == null) {
        issues.push({
          id: `entity.${entity.id}.anchor-missing`,
          severity: 'error',
          title: 'Entity anchor is missing',
          detail: `${entity.id} is attached to missing anchor ${entity.anchorId}.`,
          anchorId: entity.anchorId,
          entityId: entity.id,
        })
      } else if (anchor.occupiedBy !== entity.id) {
        issues.push({
          id: `entity.${entity.id}.anchor-not-occupied-by-entity`,
          severity: 'error',
          title: 'Entity anchor does not point back to entity',
          detail: `${entity.id} points to ${anchor.id}, but anchor.occupiedBy is ${anchor.occupiedBy ?? 'empty'}.`,
          anchorId: anchor.id,
          entityId: entity.id,
        })
      } else if (entity.parentId !== anchor.ownerId) {
        issues.push({
          id: `entity.${entity.id}.parent-anchor-owner-mismatch`,
          severity: 'error',
          title: 'Entity parent does not match anchor owner',
          detail: `${entity.id} is attached to ${anchor.id}, but parentId is ${entity.parentId ?? 'empty'} instead of ${anchor.ownerId}.`,
          anchorId: anchor.id,
          entityId: entity.id,
        })
      }
    }

    if (entity.parentId != null && world.entities[entity.parentId] == null) {
      issues.push({
        id: `entity.${entity.id}.parent-missing`,
        severity: 'error',
        title: 'Entity parent is missing',
        detail: `${entity.id} parentId points to missing entity ${entity.parentId}.`,
        entityId: entity.id,
      })
    }

    if (
      options.requireAttachedConfigEntities === true &&
      entity.locked !== true &&
      entity.anchorId == null
    ) {
      issues.push({
        id: `entity.${entity.id}.unattached-config-entity`,
        severity: 'warning',
        title: 'Configurable entity is not attached',
        detail: `${entity.id} is configurable but is not attached to an anchor.`,
        entityId: entity.id,
      })
    }
  }
}

function isStackRelationshipAllowed(world: WorldState, anchor: WorldState['anchors'][string], occupied: Entity): boolean {
  if (anchor.kind !== 'stack-top') return true
  const owner = world.entities[anchor.ownerId]
  if (owner == null) return false
  if (owner.kind === 'module' || owner.kind === 'deck-fixture') return occupied.kind === 'adapter' || occupied.kind === 'labware' || occupied.kind === 'tiprack'
  if (owner.kind === 'adapter') return occupied.kind === 'labware' || occupied.kind === 'tiprack'
  if (owner.kind === 'labware' || owner.kind === 'tiprack') return occupied.kind === 'lid'
  return false
}

function isSecondaryAnchorOccupancyAllowed(anchorId: string, occupied: Entity): boolean {
  const occupiedAnchorIds = occupied.state?.occupiedAnchorIds
  const primaryAnchorId = occupied.state?.primaryAnchorId
  return occupied.anchorId != null &&
    primaryAnchorId === occupied.anchorId &&
    Array.isArray(occupiedAnchorIds) &&
    occupiedAnchorIds.every(item => typeof item === 'string') &&
    occupiedAnchorIds.includes(anchorId)
}

function detectAttachmentCycles(world: WorldState): Set<EntityId> {
  const cyclic = new Set<EntityId>()
  Object.values(world.entities).forEach(entity => {
    const visited = new Set<EntityId>()
    let current: Entity | undefined = entity

    while (current != null) {
      if (visited.has(current.id)) {
        visited.forEach(id => cyclic.add(id))
        return
      }
      visited.add(current.id)
      const anchorOwnerId: EntityId | undefined =
        current.anchorId == null ? undefined : world.anchors[current.anchorId]?.ownerId
      const parentId: EntityId | undefined = anchorOwnerId ?? current.parentId
      current = parentId == null ? undefined : world.entities[parentId]
    }
  })
  return cyclic
}
