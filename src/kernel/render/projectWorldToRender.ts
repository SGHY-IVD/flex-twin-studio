import type { Registry } from '../registry/Registry'
import type { AssetRenderErrorReason, Material, PrimitiveRenderable, RenderEntity, RenderSnapshot, WorldState } from '../contracts'
import { addBoundsCenter } from '../geometry/transformMath'
import { TransformResolver } from '../transform/TransformResolver'

export interface RenderProjectionOptions {
  readonly interactionProxies?: 'visible' | 'hidden'
  shouldShowEntity?(entityId: string, world: WorldState): boolean
  shouldShowAnchorProxy?(anchorId: string, world: WorldState): boolean
  getAnchorProxyMaterial?(anchorId: string, world: WorldState): Material | undefined
}

export function projectWorldToRender(
  world: WorldState,
  registry: Registry,
  options: RenderProjectionOptions = {}
): RenderSnapshot {
  const entities: Record<string, RenderEntity> = {}
  const rootEntityIds: string[] = []
  const transforms = new TransformResolver(world)
  const showInteractionProxies = options.interactionProxies !== 'hidden'
  const visibleEntityIds = resolveVisibleEntityIds(world, options)

  Object.values(world.entities)
    .filter(entity => visibleEntityIds.has(entity.id))
    .forEach(entity => {
      const definition = registry.getEntityType(entity.typeId)
      const requestedAssetKey = entity.assetKey ?? definition?.assetKey
      const asset = registry.getAsset(requestedAssetKey)
      const renderId = `render:${entity.id}`
      const parentId = getRenderParentId(world, entity.id, visibleEntityIds)
      const fallback = asset?.fallback ?? {
        kind: 'box' as const,
        size: definition?.defaultBounds ?? entity.bounds?.size ?? { x: 30, y: 30, z: 30 },
        color: definition?.defaultColor ?? '#8fa3b8',
      }
      const fallbackPrimitive = primitiveFromAssetFallback(fallback)
      const material: Material = {
        color: fallback.color,
        roughness: entity.kind === 'device' || entity.kind === 'tool' ? 0.36 : 0.54,
        metalness: entity.kind === 'device' || entity.kind === 'tool' ? 0.2 : 0.04,
      }
      const assetErrorReason = getAssetRenderErrorReason(requestedAssetKey, asset)

      entities[renderId] = {
        id: renderId,
        sourceEntityId: entity.id,
        parentId,
        kind: 'mesh',
        transform:
          parentId == null
            ? transforms.resolveEntityWorldTransform(entity.id)
            : transforms.resolveEntityLocalTransformFromParent(entity.id),
        visualOffset: entity.bounds?.center,
        renderable:
          assetErrorReason == null && asset != null
            ? {
                kind: 'asset',
                assetKey: asset.key,
                fallback: fallbackPrimitive,
              }
            : {
                kind: 'asset-error',
                assetKey: requestedAssetKey,
                reason: assetErrorReason ?? 'asset-registration-missing',
                fallback: fallbackPrimitive,
              },
        material,
        selectable: {
          enabled: isEntitySelectable(entity.kind),
          targetId: entity.id,
          label: entity.label,
        },
      }

      if (parentId == null) rootEntityIds.push(renderId)
    })

  if (showInteractionProxies) Object.values(world.anchors)
    .filter(anchor => visibleEntityIds.has(anchor.ownerId))
    .filter(anchor => options.shouldShowAnchorProxy?.(anchor.id, world) ?? true)
    .forEach(anchor => {
    const renderId = `render:anchor:${anchor.id}`
    const parentId = `render:${anchor.ownerId}`
      const bounds = anchor.bounds ?? {
        center: { x: 0, y: 0, z: 0 },
        size: anchor.kind === 'deck-slot' || anchor.kind === 'addressable-area'
          ? { x: 126, y: 84, z: 3 }
          : anchor.kind === 'cutout'
            ? { x: 148, y: 98, z: 16 }
            : { x: 24, y: 24, z: 24 },
    }
    const proxyMaterial = options.getAnchorProxyMaterial?.(anchor.id, world)
    entities[renderId] = {
      id: renderId,
      sourceEntityId: anchor.ownerId,
      parentId,
      kind: 'interaction-proxy',
      transform: addBoundsCenter(transforms.resolveAnchorLocalTransform(anchor.id), bounds.center),
      renderable: {
        kind: 'box',
        size: bounds.size,
      },
      material: {
        color: proxyMaterial?.color ?? (anchor.occupiedBy == null ? '#5dd0a6' : '#78b7ff'),
        edgeColor: proxyMaterial?.edgeColor,
        edgeOpacity: proxyMaterial?.edgeOpacity,
        roughness: 0.62,
        metalness: 0.02,
        opacity: proxyMaterial?.opacity ?? (anchor.kind === 'deck-slot' || anchor.kind === 'addressable-area' ? 0.34 : 0.2),
      },
      selectable: {
        enabled:
          anchor.kind === 'deck-slot' ||
          anchor.kind === 'cutout' ||
          anchor.kind === 'addressable-area' ||
          anchor.kind === 'hardware-mount' ||
          anchor.kind === 'stack-top',
        targetId: anchor.id,
        label: anchor.label,
      },
    }
    if (parentId == null) rootEntityIds.push(renderId)
  })

  return {
    schemaVersion: 1,
    entities,
    rootEntityIds,
  }
}

function getAssetRenderErrorReason(
  requestedAssetKey: string | undefined,
  asset: { readonly uri?: string } | null
): AssetRenderErrorReason | null {
  if (requestedAssetKey == null) return 'asset-key-missing'
  if (asset == null) return 'asset-registration-missing'
  if (asset.uri == null) return 'asset-uri-missing'
  return null
}
function isEntitySelectable(kind: WorldState['entities'][string]['kind']): boolean {
  return kind !== 'marker' && kind !== 'device'
}

function getRenderParentId(world: WorldState, entityId: string, visibleEntityIds: ReadonlySet<string>): string | undefined {
  const entity = world.entities[entityId]
  if (entity == null) return undefined
  const parentId = getBusinessParentId(world, entityId)
  if (parentId != null && !visibleEntityIds.has(parentId)) return undefined
  return parentId == null ? undefined : `render:${parentId}`
}

function resolveVisibleEntityIds(world: WorldState, options: RenderProjectionOptions): Set<string> {
  const visibleEntityIds = new Set(
    Object.values(world.entities)
      .filter(entity => entity.enabled)
      .filter(entity => options.shouldShowEntity?.(entity.id, world) ?? true)
      .map(entity => entity.id)
  )

  let changed = true
  while (changed) {
    changed = false
    Array.from(visibleEntityIds).forEach(entityId => {
      const parentId = getBusinessParentId(world, entityId)
      if (parentId != null && !visibleEntityIds.has(parentId)) {
        visibleEntityIds.delete(entityId)
        changed = true
      }
    })
  }

  return visibleEntityIds
}

function getBusinessParentId(world: WorldState, entityId: string): string | undefined {
  const entity = world.entities[entityId]
  if (entity == null) return undefined
  return entity.anchorId == null ? entity.parentId : world.anchors[entity.anchorId]?.ownerId ?? entity.parentId
}

function primitiveFromAssetFallback(fallback: {
  readonly kind: 'box' | 'cylinder' | 'cone'
  readonly size?: { readonly x: number; readonly y: number; readonly z: number }
  readonly radius?: number
  readonly height?: number
}): PrimitiveRenderable {
  if (fallback.kind === 'cylinder') {
    return {
      kind: 'cylinder',
      radius: fallback.radius ?? 12,
      height: fallback.height ?? 24,
    }
  }
  if (fallback.kind === 'cone') {
    return {
      kind: 'cone',
      radius: fallback.radius ?? 12,
      height: fallback.height ?? 24,
    }
  }
  return {
    kind: 'box',
    size: fallback.size ?? { x: 24, y: 24, z: 24 },
  }
}
