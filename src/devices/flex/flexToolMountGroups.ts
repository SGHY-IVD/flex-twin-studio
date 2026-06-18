import type { Anchor, Entity, EntityTypeDefinition, WorldState } from '../../kernel'

export const FLEX_LEFT_MOUNT_ID = 'mount:left'
export const FLEX_RIGHT_MOUNT_ID = 'mount:right'
export const FLEX_96_CHANNEL_MOUNT_GROUP_ID = 'flex-96-left-right'
export const FLEX_96_CHANNEL_OCCUPIED_ANCHOR_IDS = [FLEX_LEFT_MOUNT_ID, FLEX_RIGHT_MOUNT_ID] as const

const FLEX_96_CHANNEL_TYPE_IDS = new Set([
  'flex.pipette.96.p1000',
  'flex.pipette.96.p200',
])

export interface FlexToolMountPlan {
  readonly mountGroupId: typeof FLEX_96_CHANNEL_MOUNT_GROUP_ID
  readonly primaryAnchorId: typeof FLEX_LEFT_MOUNT_ID
  readonly occupiedAnchorIds: typeof FLEX_96_CHANNEL_OCCUPIED_ANCHOR_IDS
  readonly selectedAnchorId: string
}

export function isFlex96ChannelPipetteType(typeId: string): boolean {
  return FLEX_96_CHANNEL_TYPE_IDS.has(typeId)
}

export function buildFlexToolMountPlan(
  definition: EntityTypeDefinition,
  selectedAnchor: Anchor
): FlexToolMountPlan | null {
  if (selectedAnchor.kind !== 'hardware-mount') return null
  if (!isFlex96ChannelPipetteType(definition.id)) return null
  if (!FLEX_96_CHANNEL_OCCUPIED_ANCHOR_IDS.includes(selectedAnchor.id as typeof FLEX_96_CHANNEL_OCCUPIED_ANCHOR_IDS[number])) {
    return null
  }
  return {
    mountGroupId: FLEX_96_CHANNEL_MOUNT_GROUP_ID,
    primaryAnchorId: FLEX_LEFT_MOUNT_ID,
    occupiedAnchorIds: FLEX_96_CHANNEL_OCCUPIED_ANCHOR_IDS,
    selectedAnchorId: selectedAnchor.id,
  }
}

export function getFlexToolOccupiedAnchorIds(entity: Entity): readonly string[] {
  const value = entity.state?.occupiedAnchorIds
  return Array.isArray(value) && value.every(item => typeof item === 'string')
    ? value
    : entity.anchorId == null
      ? []
      : [entity.anchorId]
}

export function isFlexSecondaryToolMountOccupancy(world: WorldState, anchor: Anchor): boolean {
  if (anchor.occupiedBy == null) return false
  const entity = world.entities[anchor.occupiedBy]
  if (entity == null || entity.anchorId == null) return false
  return entity.anchorId !== anchor.id && getFlexToolOccupiedAnchorIds(entity).includes(anchor.id)
}

export function clearFlexToolMountOccupants(world: WorldState, anchorIds: readonly string[]): string[] {
  return Array.from(new Set(
    anchorIds
      .map(anchorId => world.anchors[anchorId]?.occupiedBy)
      .filter((entityId): entityId is string => entityId != null)
  ))
}
