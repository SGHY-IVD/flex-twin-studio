import type { Anchor, Entity, EntityId, Transform, WorldState } from '../contracts'
import { addBoundsCenter, composeTransforms, makeIdentityTransform, withFrame } from '../geometry/transformMath'

export interface ResolvedEntityTransform {
  readonly entity: Entity
  readonly transform: Transform
}

export interface ResolvedAnchorTransform {
  readonly anchor: Anchor
  readonly transform: Transform
}

export class TransformResolutionError extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'TransformResolutionError'
  }
}

export class TransformResolver {
  private readonly entityCache = new Map<EntityId, Transform>()
  private readonly anchorCache = new Map<string, Transform>()

  constructor(private readonly world: WorldState) {}

  resolveEntityWorldTransform(entityId: EntityId): Transform {
    const cached = this.entityCache.get(entityId)
    if (cached != null) return cached
    return this.resolveEntity(entityId, new Set())
  }

  resolveEntityVisualTransform(entityId: EntityId): Transform {
    const entity = this.getEntity(entityId)
    return addBoundsCenter(this.resolveEntityWorldTransform(entityId), entity.bounds?.center)
  }

  resolveAnchorWorldTransform(anchorId: string): Transform {
    const cached = this.anchorCache.get(anchorId)
    if (cached != null) return cached
    return this.resolveAnchor(anchorId, new Set())
  }

  resolveAnchorVisualTransform(anchorId: string): Transform {
    const anchor = this.getAnchor(anchorId)
    return addBoundsCenter(this.resolveAnchorWorldTransform(anchorId), anchor.bounds?.center)
  }

  resolveEntityLocalTransform(entityId: EntityId): Transform {
    const entity = this.getEntity(entityId)
    return withFrame(entity.transform ?? makeIdentityTransform('local-mm'), 'local-mm')
  }

  resolveEntityLocalTransformFromParent(entityId: EntityId): Transform {
    const entity = this.getEntity(entityId)
    const local = withFrame(entity.transform ?? makeIdentityTransform('local-mm'), 'local-mm')
    if (entity.anchorId == null) return local
    const anchor = this.getAnchor(entity.anchorId)
    return composeTransforms(withFrame(anchor.transform, 'local-mm'), local)
  }

  resolveAnchorLocalTransform(anchorId: string): Transform {
    const anchor = this.getAnchor(anchorId)
    return withFrame(anchor.transform, 'local-mm')
  }

  private resolveEntity(entityId: EntityId, stack: Set<string>): Transform {
    const cacheHit = this.entityCache.get(entityId)
    if (cacheHit != null) return cacheHit
    const stackKey = `entity:${entityId}`
    if (stack.has(stackKey)) throw new TransformResolutionError(`Entity transform cycle at ${entityId}`)
    stack.add(stackKey)

    const entity = this.getEntity(entityId)
    const local = entity.transform ?? makeIdentityTransform(entity.parentId == null ? 'device-mm' : 'local-mm')
    const resolved =
      entity.anchorId != null
        ? composeTransforms(this.resolveAnchor(entity.anchorId, stack), withFrame(local, 'local-mm'))
        : entity.parentId == null
        ? withFrame(local, local.frame === 'world-mm' ? 'world-mm' : 'device-mm')
        : composeTransforms(this.resolveEntity(entity.parentId, stack), withFrame(local, 'local-mm'))

    this.entityCache.set(entityId, resolved)
    stack.delete(stackKey)
    return resolved
  }

  private resolveAnchor(anchorId: string, stack: Set<string>): Transform {
    const cacheHit = this.anchorCache.get(anchorId)
    if (cacheHit != null) return cacheHit
    const stackKey = `anchor:${anchorId}`
    if (stack.has(stackKey)) throw new TransformResolutionError(`Anchor transform cycle at ${anchorId}`)
    stack.add(stackKey)

    const anchor = this.getAnchor(anchorId)
    const resolved = composeTransforms(this.resolveEntity(anchor.ownerId, stack), withFrame(anchor.transform, 'local-mm'))
    this.anchorCache.set(anchorId, resolved)
    stack.delete(stackKey)
    return resolved
  }

  private getEntity(entityId: EntityId): Entity {
    const entity = this.world.entities[entityId]
    if (entity == null) throw new TransformResolutionError(`Unknown entity ${entityId}`)
    return entity
  }

  private getAnchor(anchorId: string): Anchor {
    const anchor = this.world.anchors[anchorId]
    if (anchor == null) throw new TransformResolutionError(`Unknown anchor ${anchorId}`)
    return anchor
  }
}
