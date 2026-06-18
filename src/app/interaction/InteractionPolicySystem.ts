import { removeEntityTree } from '../../kernel'
import type {
  Anchor,
  ConfigurationMode,
  Entity,
  EntityKind,
  EntityTypeDefinition,
  InteractionTarget,
  Material,
  Registry,
  RuleEngine,
  WorldState,
} from '../../kernel'
import {
  getFlexOfficialLabwareDefinitionForEntityTypeDefinition,
  makeFlexOfficialLabwareEntityState,
} from '../../devices/flex/officialLabwareAdapter'
import {
  evaluateFlexLabwareCompatibility,
  type FlexLabwareCompatibilityResult,
} from '../../devices/flex/flexLabwareCompatibility'
import {
  buildFlexToolMountPlan,
  clearFlexToolMountOccupants,
  getFlexToolOccupiedAnchorIds,
  isFlexSecondaryToolMountOccupancy,
} from '../../devices/flex/flexToolMountGroups'

export type ConfigurationDomain = 'labware-stack' | 'hardware' | 'structural'
export type InteractionLockReason = 'inspect-only' | 'run-locked' | 'occupied' | 'mode-restricted' | 'locked-entity'

export interface PlaceableItem {
  readonly definition: EntityTypeDefinition
  readonly anchorId: string
  readonly domain: ConfigurationDomain
  readonly compatibility?: FlexLabwareCompatibilityResult
  readonly recommended?: boolean
  readonly compatibilityTier?: 'recommended' | 'compatible'
}

export interface ReplaceableItem {
  readonly definition: EntityTypeDefinition
  readonly entityId: string
  readonly anchorId: string
  readonly domain: ConfigurationDomain
  readonly compatibility?: FlexLabwareCompatibilityResult
  readonly recommended?: boolean
  readonly compatibilityTier?: 'recommended' | 'compatible'
}

export interface RemovalPolicy {
  readonly allowed: boolean
  readonly entityId?: string
  readonly reason?: InteractionLockReason
  readonly message?: string
}

export interface StackLayer {
  readonly anchorId: string
  readonly anchorLabel: string
  readonly entityId?: string
  readonly entityLabel?: string
  readonly entityKind?: EntityKind
}

export interface TargetPolicy {
  readonly mode: ConfigurationMode
  readonly target: InteractionTarget
  readonly selectedAnchor?: Anchor
  readonly placementAnchor?: Anchor
  readonly selectedEntity?: Entity
  readonly occupiedEntity?: Entity
  readonly replacementEntity?: Entity
  readonly targetDomain?: ConfigurationDomain
  readonly acceptedKinds: readonly EntityKind[]
  readonly placeableItems: readonly PlaceableItem[]
  readonly replaceableItems: readonly ReplaceableItem[]
  readonly stackLayers: readonly StackLayer[]
  readonly removal: RemovalPolicy
  readonly locked: boolean
  readonly lockReason?: InteractionLockReason
  readonly message: string
}

export class InteractionPolicySystem {
  private readonly registry: Registry
  private readonly ruleEngine: RuleEngine

  constructor(args: { readonly registry: Registry; readonly ruleEngine: RuleEngine }) {
    this.registry = args.registry
    this.ruleEngine = args.ruleEngine
  }

  evaluate(world: WorldState, target: InteractionTarget, mode: ConfigurationMode): TargetPolicy {
    const selectedAnchor = getTargetAnchor(world, target)
    const selectedEntity = getTargetEntity(world, target)
    const occupiedEntity = selectedAnchor?.occupiedBy == null ? undefined : world.entities[selectedAnchor.occupiedBy]
    const stackAnchor = findTopStackAnchor(world, occupiedEntity?.id ?? selectedEntity?.id)
    const targetDomain = inferTargetDomain(selectedEntity ?? occupiedEntity)
    const placementAnchor = resolvePlacementAnchor(world, selectedAnchor, selectedEntity, occupiedEntity, mode)
    const stackLayers = buildStackLayers(world, selectedAnchor, selectedEntity)
    const acceptedKinds = placementAnchor == null ? [] : this.ruleEngine.getAcceptedKinds(world, placementAnchor.id)
    const placeableItems =
      placementAnchor == null || mode === 'inspect' || mode === 'run-locked'
        ? []
        : this.registry
          .listEntityTypes()
          .filter(definition => definition.kind !== 'device')
          .filter(definition => acceptedKinds.includes(definition.kind))
          .filter(definition => isKindAllowedInMode(definition.kind, mode))
          .map(definition => ({
            definition,
            placement: this.evaluateDefinitionPlacement(world, definition, placementAnchor.id),
          }))
          .filter(item => item.placement.allowed)
          .map(item => makePlaceableItem(item.definition, placementAnchor.id, item.placement.compatibility))

    const removal = getRemovalPolicy(selectedEntity ?? occupiedEntity, mode)
    const anchorReplacementEntity = findModeReplacementEntity(world, selectedAnchor, mode)
    const replaceableItems =
      anchorReplacementEntity != null
        ? this.getReplaceableItems(world, anchorReplacementEntity.id, mode, selectedAnchor?.id)
        : removal.allowed && removal.entityId != null
          ? this.getReplaceableItems(world, removal.entityId, mode)
          : []
    const lock = getLockState({
      mode,
      target,
      selectedAnchor,
      placementAnchor,
      selectedEntity,
      occupiedEntity,
      stackAnchor,
      placeableCount: placeableItems.length,
      removal,
    })

    return {
      mode,
      target,
      selectedAnchor,
      placementAnchor,
      selectedEntity,
      occupiedEntity,
      replacementEntity: anchorReplacementEntity,
      targetDomain,
      acceptedKinds,
      placeableItems,
      replaceableItems,
      stackLayers,
      removal,
      locked: lock.locked,
      lockReason: lock.reason,
      message: lock.message,
    }
  }

  canPlace(world: WorldState, entityTypeId: string, anchorId: string, mode: ConfigurationMode): boolean {
    if (mode === 'inspect' || mode === 'run-locked') return false
    const anchor = world.anchors[anchorId]
    const definition = this.registry.getEntityType(entityTypeId)
    if (anchor == null || definition == null) return false
    if (!isKindAllowedInMode(definition.kind, mode)) return false
    return this.evaluateDefinitionPlacement(world, definition, anchor.id).allowed
  }

  canRemove(world: WorldState, entityId: string, mode: ConfigurationMode): boolean {
    return getRemovalPolicy(world.entities[entityId], mode).allowed
  }

  canReplace(world: WorldState, entityId: string, entityTypeId: string, mode: ConfigurationMode): boolean {
    return this.getReplaceableItems(world, entityId, mode)
      .some(item => item.definition.id === entityTypeId)
  }

  shouldShowAnchorProxy(world: WorldState, anchorId: string, mode: ConfigurationMode): boolean {
    if (mode === 'inspect' || mode === 'run-locked') return false
    const anchor = world.anchors[anchorId]
    if (anchor == null) return false
    if (isFlexSecondaryToolMountOccupancy(world, anchor)) return false
    return mode === 'hardware-setup'
      ? isHardwareSetupAnchor(world, anchor)
      : isConsumableSetupAnchor(world, anchor)
  }

  getAnchorProxyMaterial(world: WorldState, anchorId: string, mode: ConfigurationMode): Material | undefined {
    const anchor = world.anchors[anchorId]
    if (anchor == null) return undefined
    if (mode === 'hardware-setup') {
      return {
        color: anchor.kind === 'hardware-mount'
          ? '#ffb86b'
          : anchor.occupiedBy == null
            ? '#f97316'
            : '#ef4444',
        edgeColor: '#fed7aa',
        edgeOpacity: 0.86,
        opacity: anchor.kind === 'cutout' ? 0.12 : 0.1,
      }
    }
    if (mode === 'consumable-setup') {
      return {
        color: anchor.kind === 'stack-top'
          ? '#38bdf8'
          : anchor.occupiedBy == null
            ? '#14b8a6'
            : '#60a5fa',
        edgeColor: '#99f6e4',
        edgeOpacity: 0.72,
        opacity: anchor.kind === 'addressable-area' || anchor.kind === 'deck-slot' ? 0.1 : 0.08,
      }
    }
    return undefined
  }

  shouldShowEntity(world: WorldState, entityId: string, mode: ConfigurationMode): boolean {
    const entity = world.entities[entityId]
    if (entity == null) return false
    if (mode !== 'hardware-setup') return true
    return getKindDomain(entity.kind) !== 'labware-stack'
  }

  private evaluateDefinitionPlacement(
    world: WorldState,
    definition: EntityTypeDefinition,
    anchorId: string
  ): { readonly allowed: boolean; readonly compatibility?: FlexLabwareCompatibilityResult } {
    const anchor = world.anchors[anchorId]
    if (anchor == null) return { allowed: false }
    if (!isStackPlacementAllowed(world, definition.kind, anchor)) return { allowed: false }
    const placementWorld = makePolicyPlacementWorld(world, definition, anchor)
    const placementAnchorId = buildFlexToolMountPlan(definition, anchor)?.primaryAnchorId ?? anchor.id
    const placementAnchor = placementWorld.anchors[placementAnchorId]
    if (placementAnchor == null) return { allowed: false }
    const entity = makePolicyEntity(definition, placementAnchor)
    const ruleResult = this.ruleEngine.canPlace(placementWorld, entity, placementAnchor.id)
    if (!ruleResult.ok) return { allowed: false }

    const labware = getFlexOfficialLabwareDefinitionForEntityTypeDefinition(definition)
    if (labware == null) return { allowed: true }
    const compatibility = evaluateFlexLabwareCompatibility(placementWorld, placementAnchor.id, labware)
    return {
      allowed: compatibility.compatible,
      compatibility,
    }
  }

  private getReplaceableItems(
    world: WorldState,
    entityId: string,
    mode: ConfigurationMode,
    selectedAnchorId?: string
  ): ReplaceableItem[] {
    const entity = world.entities[entityId]
    if (entity == null || entity.anchorId == null) return []
    const anchor = world.anchors[selectedAnchorId ?? entity.anchorId]
    if (anchor == null) return []
    const replacementWorld = makeReplacementWorld(world, entity)
    return this.registry
      .listEntityTypes()
      .filter(definition => definition.kind !== 'device')
      .filter(definition => anchor.accepts.includes(definition.kind))
      .filter(definition => isKindAllowedInMode(definition.kind, mode))
      .map(definition => ({
        definition,
        placement: this.evaluateDefinitionPlacement(replacementWorld, definition, anchor.id),
      }))
      .filter(item => item.placement.allowed)
      .map(item => makeReplaceableItem(entityId, item.definition, anchor.id, item.placement.compatibility))
  }
}

function makePlaceableItem(
  definition: EntityTypeDefinition,
  anchorId: string,
  compatibility?: FlexLabwareCompatibilityResult
): PlaceableItem {
  return {
    definition,
    anchorId,
    domain: getKindDomain(definition.kind),
    compatibility,
    recommended: compatibility?.recommended ?? false,
    compatibilityTier: compatibility?.recommended === true ? 'recommended' : 'compatible',
  }
}

function makeReplaceableItem(
  entityId: string,
  definition: EntityTypeDefinition,
  anchorId: string,
  compatibility?: FlexLabwareCompatibilityResult
): ReplaceableItem {
  return {
    definition,
    entityId,
    anchorId,
    domain: getKindDomain(definition.kind),
    compatibility,
    recommended: compatibility?.recommended ?? false,
    compatibilityTier: compatibility?.recommended === true ? 'recommended' : 'compatible',
  }
}

export function getKindDomain(kind: EntityKind): ConfigurationDomain {
  if (kind === 'tool' || kind === 'gripper' || kind === 'module' || kind === 'deck-fixture') return 'hardware'
  if (kind === 'deck-slot' || kind === 'device' || kind === 'room' || kind === 'avatar' || kind === 'marker') {
    return 'structural'
  }
  return 'labware-stack'
}

export function isKindAllowedInMode(kind: EntityKind, mode: ConfigurationMode): boolean {
  if (mode === 'run-locked' || mode === 'inspect') return false
  const domain = getKindDomain(kind)
  if (mode === 'hardware-setup') return domain === 'hardware'
  return domain === 'labware-stack'
}

function isHardwareSetupAnchor(world: WorldState, anchor: Anchor): boolean {
  if (anchor.kind === 'hardware-mount') return true
  return anchor.kind === 'cutout'
}

function isConsumableSetupAnchor(world: WorldState, anchor: Anchor): boolean {
  if (anchor.kind === 'hardware-mount') return false
  if (anchor.kind === 'cutout') return false
  if (anchor.kind === 'addressable-area' || anchor.kind === 'deck-slot') {
    if (anchor.occupiedBy == null) return true
    const occupied = world.entities[anchor.occupiedBy]
    return occupied == null ? false : findTopStackAnchor(world, occupied.id) != null
  }
  if (anchor.kind !== 'stack-top') return false
  if (anchor.occupiedBy != null) return false
  return canStackAnchorAcceptConsumables(world, anchor)
}

function getTargetAnchor(world: WorldState, target: InteractionTarget): Anchor | undefined {
  if (target.kind !== 'anchor') return undefined
  return world.anchors[target.anchorId]
}

function getTargetEntity(world: WorldState, target: InteractionTarget): Entity | undefined {
  if (target.kind === 'entity') return world.entities[target.entityId]
  if (target.kind === 'well') return world.entities[target.labwareId]
  if (target.kind === 'screen-region') return world.entities[target.screenId]
  return undefined
}

function resolvePlacementAnchor(
  world: WorldState,
  selectedAnchor: Anchor | undefined,
  selectedEntity: Entity | undefined,
  occupiedEntity: Entity | undefined,
  mode: ConfigurationMode
): Anchor | undefined {
  if (mode === 'inspect' || mode === 'run-locked') return undefined
  const entityForStack = occupiedEntity ?? selectedEntity
  const stackAnchor = findTopStackAnchor(world, entityForStack?.id)

  if (mode === 'consumable-setup') {
    if (stackAnchor != null && stackAnchor.occupiedBy == null) return stackAnchor
    if (
      selectedAnchor != null &&
      selectedAnchor.kind === 'addressable-area' &&
      selectedAnchor.occupiedBy == null
    ) return selectedAnchor
    return undefined
  }

  if (
    selectedAnchor != null &&
    (selectedAnchor.kind === 'cutout' || selectedAnchor.kind === 'hardware-mount') &&
    selectedAnchor.occupiedBy == null
  ) return selectedAnchor
  return undefined
}

function findModeReplacementEntity(
  world: WorldState,
  selectedAnchor: Anchor | undefined,
  mode: ConfigurationMode
): Entity | undefined {
  if (
    mode !== 'hardware-setup' ||
    (selectedAnchor?.kind !== 'cutout' && selectedAnchor?.kind !== 'deck-slot' && selectedAnchor?.kind !== 'hardware-mount') ||
    selectedAnchor.occupiedBy == null
  ) {
    return undefined
  }
  const occupied = world.entities[selectedAnchor.occupiedBy]
  if (occupied == null || occupied.locked === true) return undefined
  const domain = getKindDomain(occupied.kind)
  return domain === 'hardware' ? occupied : undefined
}

function makePolicyPlacementWorld(
  world: WorldState,
  definition: EntityTypeDefinition,
  anchor: Anchor
): WorldState {
  const plan = buildFlexToolMountPlan(definition, anchor)
  if (plan == null) return world
  const occupants = clearFlexToolMountOccupants(world, plan.occupiedAnchorIds)
  return occupants.reduce((currentWorld, entityId) => removeEntityTree(currentWorld, entityId), world)
}

function makeReplacementWorld(world: WorldState, entity: Entity): WorldState {
  const occupiedAnchorIds = getFlexToolOccupiedAnchorIds(entity)
  const occupants = clearFlexToolMountOccupants(world, occupiedAnchorIds)
  const roots = occupants.length === 0 ? [entity.id] : occupants
  return Array.from(new Set(roots)).reduce(
    (currentWorld, entityId) => removeEntityTree(currentWorld, entityId),
    world
  )
}

function findTopStackAnchor(world: WorldState, entityId: string | undefined): Anchor | undefined {
  if (entityId == null) return undefined
  let currentEntityId: string | undefined = entityId
  let topStackAnchor: Anchor | undefined
  const visited = new Set<string>()

  while (currentEntityId != null && !visited.has(currentEntityId)) {
    visited.add(currentEntityId)
    const stackAnchor = Object.values(world.anchors).find(
      anchor => anchor.ownerId === currentEntityId && anchor.kind === 'stack-top'
    )
    if (stackAnchor == null) return topStackAnchor
    topStackAnchor = stackAnchor
    currentEntityId = stackAnchor.occupiedBy
  }

  return topStackAnchor
}

function buildStackLayers(
  world: WorldState,
  selectedAnchor: Anchor | undefined,
  selectedEntity: Entity | undefined
): StackLayer[] {
  const layers: StackLayer[] = []
  let anchor = selectedAnchor
  if (anchor == null && selectedEntity?.anchorId != null) {
    anchor = world.anchors[selectedEntity.anchorId]
  }
  const visitedAnchors = new Set<string>()

  while (anchor != null && !visitedAnchors.has(anchor.id)) {
    visitedAnchors.add(anchor.id)
    const entity = anchor.occupiedBy == null ? undefined : world.entities[anchor.occupiedBy]
    layers.push({
      anchorId: anchor.id,
      anchorLabel: anchor.label,
      entityId: entity?.id,
      entityLabel: entity?.label,
      entityKind: entity?.kind,
    })
    anchor = entity == null ? undefined : Object.values(world.anchors).find(
      candidate => candidate.ownerId === entity.id && candidate.kind === 'stack-top'
    )
  }

  return layers
}

function getRemovalPolicy(entity: Entity | undefined, mode: ConfigurationMode): RemovalPolicy {
  if (entity == null) return { allowed: false }
  if (entity.locked === true) {
    return {
      allowed: false,
      entityId: entity.id,
      reason: 'locked-entity',
      message: `${entity.label} is a locked structural entity.`,
    }
  }
  if (mode === 'run-locked') {
    return {
      allowed: false,
      entityId: entity.id,
      reason: 'run-locked',
      message: 'The workbench is locked while a run is active.',
    }
  }
  if (mode === 'inspect') {
    return {
      allowed: false,
      entityId: entity.id,
      reason: 'inspect-only',
      message: 'Inspect mode does not change the device state.',
    }
  }
  if (!isKindAllowedInMode(entity.kind, mode)) {
    return {
      allowed: false,
      entityId: entity.id,
      reason: 'mode-restricted',
      message: `${entity.label} belongs to ${getKindDomain(entity.kind)} setup.`,
    }
  }
  return { allowed: true, entityId: entity.id }
}

function getLockState(args: {
  readonly mode: ConfigurationMode
  readonly target: InteractionTarget
  readonly selectedAnchor?: Anchor
  readonly placementAnchor?: Anchor
  readonly selectedEntity?: Entity
  readonly occupiedEntity?: Entity
  readonly stackAnchor?: Anchor
  readonly placeableCount: number
  readonly removal: RemovalPolicy
}): { readonly locked: boolean; readonly reason?: InteractionLockReason; readonly message: string } {
  if (args.target.kind === 'empty') {
    return { locked: false, message: 'Select a deck slot, hardware mount, or entity to configure.' }
  }
  if (args.mode === 'run-locked') {
    return {
      locked: true,
      reason: 'run-locked',
      message: 'Run lock is active. Structural configuration is disabled.',
    }
  }
  if (args.mode === 'inspect') {
    return {
      locked: true,
      reason: 'inspect-only',
      message: 'Inspect mode is read-only.',
    }
  }
  if (args.placeableCount > 0) {
    return {
      locked: false,
      message: `Ready to place ${args.placeableCount} compatible item${args.placeableCount === 1 ? '' : 's'}.`,
    }
  }
  if (args.removal.allowed) {
    return {
      locked: false,
      message: 'Selected item can be removed or replaced from the current setup mode.',
    }
  }
  if (args.stackAnchor?.occupiedBy != null) {
    return {
      locked: true,
      reason: 'occupied',
      message: 'The top of this stack is already occupied.',
    }
  }
  if (args.selectedAnchor?.occupiedBy != null && args.stackAnchor == null) {
    return {
      locked: true,
      reason: 'occupied',
      message: `${args.selectedAnchor.label} is already occupied.`,
    }
  }
  if (args.removal.reason != null) {
    return {
      locked: true,
      reason: args.removal.reason,
      message: args.removal.message ?? 'The selected item is locked by the current mode.',
    }
  }
  return {
    locked: true,
    reason: 'mode-restricted',
    message: 'No compatible actions are available in the current setup mode.',
  }
}

function inferTargetDomain(entity: Entity | undefined): ConfigurationDomain | undefined {
  return entity == null ? undefined : getKindDomain(entity.kind)
}

function isStackPlacementAllowed(world: WorldState, kind: EntityKind, anchor: Anchor): boolean {
  if (anchor.kind !== 'stack-top') return true
  const owner = world.entities[anchor.ownerId]
  if (owner == null) return false
  if (owner.kind === 'module') return kind === 'adapter' || kind === 'labware' || kind === 'tiprack'
  if (owner.kind === 'adapter') return kind === 'labware' || kind === 'tiprack'
  if (owner.kind === 'labware' || owner.kind === 'tiprack') return kind === 'lid'
  return false
}

function canStackAnchorAcceptConsumables(world: WorldState, anchor: Anchor): boolean {
  return anchor.accepts.some(kind => getKindDomain(kind) === 'labware-stack' && isStackPlacementAllowed(world, kind, anchor))
}

function makePolicyEntity(definition: EntityTypeDefinition, anchor: Anchor): Entity {
  const labware = getFlexOfficialLabwareDefinitionForEntityTypeDefinition(definition)
  return {
    id: `policy:${definition.id}:${anchor.id}`,
    kind: definition.kind,
    typeId: definition.id,
    label: definition.label,
    enabled: true,
    parentId: anchor.ownerId,
    anchorId: anchor.id,
    transform: {
      frame: 'local-mm',
      position: { x: 0, y: 0, z: 0 },
    },
    bounds: {
      center: {
        x: definition.defaultBounds.x / 2,
        y: definition.defaultBounds.y / 2,
        z: definition.defaultBounds.z / 2,
      },
      size: definition.defaultBounds,
    },
    capabilities: definition.capabilities.map(kind => ({ kind })),
    state: labware == null ? undefined : makeFlexOfficialLabwareEntityState(labware, labware.entityTypeId),
    assetKey: definition.assetKey,
  }
}
