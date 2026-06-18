import type { Entity, PlacementRule, RuleResult, WorldState } from '../../kernel'
import { makeKindPlacementRule } from '../../kernel'
import {
  canFlexFixtureMountToCutout,
  getFlexCutoutIdFromAnchorId,
  getFlexDeckFixtureIdFromTypeId,
} from './flexOfficialGeometry'
import { validateFlexLabwarePlacement } from './flexLabwareCompatibility'

export const FLEX_PLACEMENT_RULES: readonly PlacementRule[] = [
  makeKindPlacementRule('flex.deck-fixtures-only-on-cutouts', 'Deck fixtures install into cutouts', 'deck-fixture', canUseDeckFixtureCutout),
  makeKindPlacementRule('flex.modules-only-on-cutouts', 'Modules install into cutouts', 'module', canUseModuleCutout),
  makeKindPlacementRule('flex.labware-on-addressable-areas', 'Labware can sit on addressable areas or stack tops', 'labware', canUseAddressableAreaOrStackTop),
  makeKindPlacementRule('flex.tiprack-on-addressable-areas', 'Tip racks can sit on addressable areas or stack tops', 'tiprack', canUseAddressableAreaOrStackTop),
  makeKindPlacementRule('flex.adapter-on-addressable-areas', 'Adapters can sit on addressable areas or stack tops', 'adapter', canUseAddressableAreaOrStackTop),
  makeKindPlacementRule('flex.tool-on-mount', 'Tools install on hardware mounts', 'tool', canUseHardwareMount),
  makeKindPlacementRule('flex.gripper-on-mount', 'Gripper installs on the gripper mount', 'gripper', (world, anchorId) => {
    return anchorId === 'mount:gripper'
      ? { ok: true }
      : { ok: false, reason: 'The gripper belongs on the gripper mount.', severity: 'error' }
  }),
]

function canUseDeckFixtureCutout(world: WorldState, anchorId: string, entity: Entity): RuleResult {
  const anchor = world.anchors[anchorId]
  if (anchor?.kind !== 'cutout') {
    return { ok: false, reason: 'This item must be installed into a deck cutout.', severity: 'error' }
  }
  const cutoutId = getFlexCutoutIdFromAnchorId(anchorId)
  const fixtureId = getFlexDeckFixtureIdFromTypeId(entity.typeId)
  if (cutoutId == null || fixtureId == null) {
    return { ok: false, reason: 'Deck fixture has no Flex cutout fixture definition.', severity: 'error' }
  }
  return canFlexFixtureMountToCutout(fixtureId, cutoutId)
    ? { ok: true }
    : { ok: false, reason: `${entity.label} cannot mount to ${anchor.label}.`, severity: 'error' }
}

function canUseAddressableAreaOrStackTop(world: WorldState, anchorId: string, entity: Entity): RuleResult {
  const anchor = world.anchors[anchorId]
  if (anchor?.kind !== 'addressable-area' && anchor?.kind !== 'stack-top') {
    return { ok: false, reason: 'This item must be placed on an addressable area or stack top.', severity: 'error' }
  }
  return validateFlexLabwarePlacement(world, anchorId, entity)
}

function canUseModuleCutout(world: WorldState, anchorId: string, entity: Entity): RuleResult {
  const anchor = world.anchors[anchorId]
  if (anchor?.kind !== 'cutout') {
    return { ok: false, reason: 'Modules must be placed on cutouts.', severity: 'error' }
  }
  const cutoutId = getFlexCutoutIdFromAnchorId(anchorId)
  const fixtureId = getFlexDeckFixtureIdFromTypeId(entity.typeId)
  if (cutoutId == null || fixtureId == null) {
    return { ok: false, reason: 'Module has no Flex cutout fixture definition.', severity: 'error' }
  }
  return canFlexFixtureMountToCutout(fixtureId, cutoutId)
    ? { ok: true }
    : { ok: false, reason: `${entity.label} cannot mount to ${anchor.label}.`, severity: 'error' }
}

function canUseHardwareMount(world: WorldState, anchorId: string): RuleResult {
  const anchor = world.anchors[anchorId]
  return anchor?.kind === 'hardware-mount'
    ? { ok: true }
    : { ok: false, reason: 'Hardware must be installed on a hardware mount.', severity: 'error' }
}
