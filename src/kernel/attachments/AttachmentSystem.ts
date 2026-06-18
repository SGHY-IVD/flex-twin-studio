import type { Anchor, Entity, EntityId, RuleResult, WorldState } from '../contracts'
import { makeIdentityTransform } from '../geometry/transformMath'
import { TransformResolver } from '../transform/TransformResolver'

export interface AttachEntityOptions {
  readonly createAnchorsForEntity?: (entity: Entity, anchor: Anchor, world: WorldState) => readonly Anchor[]
}

export class AttachmentError extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'AttachmentError'
  }
}

export function attachEntityToAnchor(
  world: WorldState,
  entity: Entity,
  anchorId: string,
  options: AttachEntityOptions = {}
): WorldState {
  const anchor = world.anchors[anchorId]
  if (anchor == null) throw new AttachmentError(`Unknown anchor ${anchorId}`)
  const validation = validateAttachment(world, entity, anchor)
  if (!validation.ok) throw new AttachmentError(validation.reason ?? 'Attachment is not allowed.')

  const detachedWorld = detachEntityFromAnchor(world, entity.id)
  const currentAnchor = detachedWorld.anchors[anchorId]
  if (currentAnchor == null) throw new AttachmentError(`Unknown anchor ${anchorId}`)

  const attachedEntity: Entity = {
    ...entity,
    enabled: true,
    parentId: currentAnchor.ownerId,
    anchorId: currentAnchor.id,
    transform: makeIdentityTransform('local-mm'),
  }
  const generatedAnchors = options.createAnchorsForEntity?.(attachedEntity, currentAnchor, detachedWorld) ?? []

  return {
    ...detachedWorld,
    entities: {
      ...detachedWorld.entities,
      [attachedEntity.id]: attachedEntity,
    },
    anchors: {
      ...detachedWorld.anchors,
      [currentAnchor.id]: {
        ...currentAnchor,
        occupiedBy: attachedEntity.id,
      },
      ...Object.fromEntries(generatedAnchors.map(anchor => [anchor.id, anchor])),
    },
  }
}

export function moveEntityToAnchor(
  world: WorldState,
  entityId: EntityId,
  anchorId: string,
  options: AttachEntityOptions = {}
): WorldState {
  const entity = world.entities[entityId]
  if (entity == null) throw new AttachmentError(`Unknown entity ${entityId}`)
  if (entity.locked) throw new AttachmentError(`${entity.label} is locked.`)
  return attachEntityToAnchor(world, entity, anchorId, options)
}

export function detachEntityFromAnchor(world: WorldState, entityId: EntityId): WorldState {
  const entity = world.entities[entityId]
  if (entity == null) return world
  const worldTransform = new TransformResolver(world).resolveEntityWorldTransform(entity.id)

  const anchors = Object.fromEntries(
    Object.entries(world.anchors).map(([id, anchor]) => [
      id,
      anchor.occupiedBy === entityId ? { ...anchor, occupiedBy: undefined } : anchor,
    ])
  )

  return {
    ...world,
    entities: {
      ...world.entities,
      [entity.id]: {
        ...entity,
        parentId: undefined,
        anchorId: undefined,
        transform: worldTransform,
      },
    },
    anchors,
  }
}

export function removeEntityTree(world: WorldState, entityId: EntityId): WorldState {
  const root = world.entities[entityId]
  if (root == null || root.locked) return world
  const removedIds = collectEntityTree(world, entityId)

  const entities = { ...world.entities }
  removedIds.forEach(id => {
    delete entities[id]
  })

  const anchors = Object.fromEntries(
    Object.entries(world.anchors)
      .filter(([, anchor]) => !removedIds.has(anchor.ownerId))
      .map(([id, anchor]) => [
        id,
        anchor.occupiedBy != null && removedIds.has(anchor.occupiedBy)
          ? { ...anchor, occupiedBy: undefined }
          : anchor,
      ])
  )

  return {
    ...world,
    entities,
    anchors,
    selection: {},
  }
}

export function validateAttachment(world: WorldState, entity: Entity, anchor: Anchor): RuleResult {
  if (anchor.occupiedBy != null && anchor.occupiedBy !== entity.id) {
    return { ok: false, reason: `${anchor.label} is already occupied.`, severity: 'error' }
  }
  if (!anchor.accepts.includes(entity.kind)) {
    return {
      ok: false,
      reason: `${entity.kind} cannot be attached to ${anchor.kind}.`,
      severity: 'error',
    }
  }
  if (anchor.ownerId === entity.id || isDescendantOf(world, anchor.ownerId, entity.id)) {
    return {
      ok: false,
      reason: `Attaching ${entity.id} to ${anchor.id} would create a parent cycle.`,
      severity: 'error',
    }
  }
  return { ok: true }
}

export function collectEntityTree(world: WorldState, rootId: EntityId): Set<EntityId> {
  const removed = new Set<EntityId>([rootId])
  let changed = true
  while (changed) {
    changed = false
    Object.values(world.entities).forEach(entity => {
      const anchorOwnerId = entity.anchorId == null ? undefined : world.anchors[entity.anchorId]?.ownerId
      const attachedParentId = anchorOwnerId ?? entity.parentId
      if (attachedParentId != null && removed.has(attachedParentId) && !removed.has(entity.id)) {
        removed.add(entity.id)
        changed = true
      }
    })
  }
  return removed
}

function isDescendantOf(world: WorldState, candidateId: EntityId, ancestorId: EntityId): boolean {
  let current = world.entities[candidateId]
  const visited = new Set<EntityId>()
  while (current != null) {
    const anchorOwnerId = current.anchorId == null ? undefined : world.anchors[current.anchorId]?.ownerId
    const parentId = anchorOwnerId ?? current.parentId
    if (parentId == null) return false
    if (parentId === ancestorId) return true
    if (visited.has(current.id)) return true
    visited.add(current.id)
    current = world.entities[parentId]
  }
  return false
}
