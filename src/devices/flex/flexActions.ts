import type { ActionHandler, ActionResult, Anchor, Entity, EntityTypeDefinition, WorldState } from '../../kernel'
import { ActionRunner, Registry, RuleEngine, attachEntityToAnchor, removeEntityTree } from '../../kernel'
import { makeAddressableAreaAnchors } from './createFlexWorld'
import {
  canFlexFixtureMountToCutout,
  getFlexCutoutIdFromAnchorId,
  getFlexCutoutAnchorId,
  getFlexDeckFixtureEntityId,
  getFlexDeckFixtureIdFromTypeId,
  getFlexDeckFixtureTypeId,
  getFlexFixtureDefinitionForEntityType,
  getFlexFixtureDefinition,
  type FlexCutoutId,
  type FlexDeckFixtureDefinition,
  type FlexDeckFixtureId,
} from './flexOfficialGeometry'
import {
  buildFlexToolMountPlan,
  clearFlexToolMountOccupants,
  getFlexToolOccupiedAnchorIds,
  type FlexToolMountPlan,
  isFlex96ChannelPipetteType,
} from './flexToolMountGroups'
import {
  getFlexOfficialLabwareDefinitionByEntityType,
  makeFlexOfficialLabwareEntityState,
} from './officialLabwareAdapter'

export const FLEX_ACTIONS = {
  placeEntity: 'flex.placeEntity',
  replaceEntity: 'flex.replaceEntity',
  removeEntity: 'flex.removeEntity',
  selectTarget: 'flex.selectTarget',
} as const

export interface PlaceEntityPayload {
  readonly entityTypeId: string
  readonly anchorId: string
}

export interface RemoveEntityPayload {
  readonly entityId: string
}

export interface ReplaceEntityPayload {
  readonly entityId: string
  readonly entityTypeId: string
}

export interface SelectTargetPayload {
  readonly targetId?: string
}

export function createFlexActionRunner(registry: Registry, ruleEngine: RuleEngine): ActionRunner {
  const runner = new ActionRunner()
  runner.register(FLEX_ACTIONS.placeEntity, createPlaceEntityHandler(registry, ruleEngine))
  runner.register(FLEX_ACTIONS.replaceEntity, createReplaceEntityHandler(registry, ruleEngine))
  runner.register(FLEX_ACTIONS.removeEntity, removeEntityHandler)
  runner.register(FLEX_ACTIONS.selectTarget, selectTargetHandler)
  return runner
}

function createPlaceEntityHandler(
  registry: Registry,
  ruleEngine: RuleEngine
): ActionHandler<PlaceEntityPayload> {
  return (world, action) => {
    return placeEntityAtAnchor(world, action.id, action.payload.entityTypeId, action.payload.anchorId, registry, ruleEngine)
  }
}

function createReplaceEntityHandler(
  registry: Registry,
  ruleEngine: RuleEngine
): ActionHandler<ReplaceEntityPayload> {
  return (world, action) => {
    const existing = world.entities[action.payload.entityId]
    if (existing == null) throw new Error(`Unknown entity ${action.payload.entityId}`)
    if (existing.locked === true) throw new Error(`${existing.label} is locked.`)
    if (existing.anchorId == null) throw new Error(`${existing.label} is not attached to an anchor.`)
    const anchorId = existing.anchorId
    return placeEntityAtAnchor(
      world,
      action.id,
      action.payload.entityTypeId,
      anchorId,
      registry,
      ruleEngine,
      { replacingEntityId: existing.id }
    )
  }
}

function placeEntityAtAnchor(
  world: WorldState,
  actionId: string,
  entityTypeId: string,
  anchorId: string,
  registry: Registry,
  ruleEngine: RuleEngine,
  options: { readonly replacingEntityId?: string } = {}
): ActionResult {
  const definition = registry.getEntityType(entityTypeId)
  const anchor = world.anchors[anchorId]
  if (definition == null) throw new Error(`Unknown entity type ${entityTypeId}`)
  if (anchor == null) throw new Error(`Unknown anchor ${anchorId}`)

  const fixturePlan = buildFixtureInstallPlan(definition, anchor, registry)
  if (fixturePlan != null) {
    return installFixturePlan(world, actionId, fixturePlan, registry, ruleEngine, options)
  }

  const toolMountPlan = buildFlexToolMountPlan(definition, anchor)
  if (toolMountPlan != null) {
    return installToolMountPlan(world, actionId, definition, toolMountPlan, ruleEngine, options)
  }

  const placementWorld = options.replacingEntityId == null
    ? world
    : removeEntityTree(world, options.replacingEntityId)
  const placementAnchor = placementWorld.anchors[anchorId]
  if (placementAnchor == null) throw new Error(`Unknown anchor ${anchorId}`)

  const entity = makeEntityForAnchor(definition, placementAnchor)
  const ruleResult = ruleEngine.canPlace(placementWorld, entity, placementAnchor.id)
  if (!ruleResult.ok) throw new Error(ruleResult.reason ?? 'Placement is not allowed.')

  const nextWorld = attachEntityToAnchor(placementWorld, entity, placementAnchor.id, {
    createAnchorsForEntity: makeAnchorsForEntity,
  })
  return {
    world: {
      ...nextWorld,
      selection: {
        selectedEntityId: entity.id,
      },
    },
    presentation: {
      id: `present:${actionId}`,
      steps: [
        {
          kind: 'highlight-entity' as const,
          entityId: entity.id,
          mode: 'selection' as const,
          durationMs: 400,
        },
      ],
    },
  }
}

const removeEntityHandler: ActionHandler<RemoveEntityPayload> = (world, action) => {
  const rootIds = collectFixtureInstanceRootIds(world, action.payload.entityId)
  const nextWorld = rootIds.reduce(
    (currentWorld, entityId) => removeEntityTree(currentWorld, entityId),
    world
  )
  return {
    world: nextWorld,
  }
}

const selectTargetHandler: ActionHandler<SelectTargetPayload> = (world, action) => {
  const targetId = action.payload.targetId
  const selectedEntityId =
    targetId == null
      ? undefined
      : world.entities[targetId] != null
        ? targetId
        : world.anchors[targetId]?.occupiedBy

  return {
    world: {
      ...world,
      selection: {
        selectedEntityId,
      },
    },
  }
}

function makeEntityForAnchor(definition: EntityTypeDefinition, anchor: Anchor): Entity {
  const fixtureId = getFlexDeckFixtureIdFromTypeId(definition.id)
  const cutoutId = fixtureId == null ? null : getFlexCutoutIdFromAnchorId(anchor.id)
  const id = fixtureId != null && cutoutId != null
    ? getFlexDeckFixtureEntityId(cutoutId, fixtureId)
    : `${definition.id.replace(/[^a-z0-9]+/gi, '-')}-${anchor.id.replace(/[^a-z0-9]+/gi, '-')}`
  const defaultBounds = definition.defaultBounds
  const fixture = cutoutId == null ? null : getFlexFixtureDefinitionForEntityType(definition.id)
  const labware = getFlexOfficialLabwareDefinitionByEntityType(definition.id) ??
    getOfficialLabwareDefinitionFromAlias(definition)
  return {
    id,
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
      center: { x: defaultBounds.x / 2, y: defaultBounds.y / 2, z: defaultBounds.z / 2 },
      size: defaultBounds,
    },
    state: fixture != null && cutoutId != null
      ? makeFixtureEntityState(
          {
            cutoutId,
            fixtureId: fixture.id,
            fixture,
            anchorId: anchor.id,
            definition,
          },
          {
            selectedCutoutId: cutoutId,
            selectedFixtureId: fixture.id,
            parts: [],
            fixtureGroupPlan: { [cutoutId]: fixture.id },
            fixtureInstanceId: getFlexDeckFixtureEntityId(cutoutId, fixture.id),
          }
        )
      : labware == null
        ? undefined
        : makeFlexOfficialLabwareEntityState(labware, labware.entityTypeId),
    capabilities: definition.capabilities.map(kind => ({ kind })),
    assetKey: definition.assetKey,
  }
}

function makeToolMountEntity(
  definition: EntityTypeDefinition,
  primaryAnchor: Anchor,
  plan: FlexToolMountPlan
): Entity {
  const entity = makeEntityForAnchor(definition, primaryAnchor)
  const officialName = definition.tags
    ?.find(tag => tag.startsWith('officialName:'))
    ?.slice('officialName:'.length)
  return {
    ...entity,
    state: {
      ...(entity.state ?? {}),
      mountGroupId: plan.mountGroupId,
      primaryAnchorId: plan.primaryAnchorId,
      occupiedAnchorIds: [...plan.occupiedAnchorIds],
      selectedAnchorId: plan.selectedAnchorId,
      ...(officialName == null ? {} : { officialName }),
    },
  }
}

function getOfficialLabwareDefinitionFromAlias(definition: EntityTypeDefinition) {
  const officialTypeTag = definition.tags?.find(tag => tag.startsWith('officialType:'))
  const officialTypeId = officialTypeTag?.slice('officialType:'.length)
  return officialTypeId == null ? null : getFlexOfficialLabwareDefinitionByEntityType(officialTypeId)
}

function makeAnchorsForEntity(entity: Entity, anchor: Anchor): readonly Anchor[] {
  if (entity.kind === 'deck-fixture' || entity.kind === 'module') {
    const fixture = getFlexFixtureDefinitionForEntityType(entity.typeId)
    const cutoutId = getFlexCutoutIdFromAnchorId(anchor.id)
    if (fixture == null || cutoutId == null || !canFlexFixtureMountToCutout(fixture.id, cutoutId)) return []
    return makeAddressableAreaAnchors(cutoutId, fixture, entity.id)
  }
  return makeStackAnchors(entity)
}

interface FixtureInstallPlan {
  readonly selectedCutoutId: FlexCutoutId
  readonly selectedFixtureId: FlexDeckFixtureId
  readonly parts: readonly FixtureInstallPart[]
  readonly fixtureInstanceId: string
  readonly fixtureGroupPlan: Record<string, string>
}

interface FixtureInstallPart {
  readonly cutoutId: FlexCutoutId
  readonly fixtureId: FlexDeckFixtureId
  readonly fixture: FlexDeckFixtureDefinition
  readonly anchorId: string
  readonly definition: EntityTypeDefinition
}

function buildFixtureInstallPlan(
  definition: EntityTypeDefinition,
  anchor: Anchor,
  registry: Registry
): FixtureInstallPlan | null {
  if (anchor.kind !== 'cutout') return null
  const selectedFixtureId = getFlexDeckFixtureIdFromTypeId(definition.id)
  const selectedCutoutId = selectedFixtureId == null ? null : getFlexCutoutIdFromAnchorId(anchor.id)
  if (selectedFixtureId == null || selectedCutoutId == null) return null
  const selectedFixture = getFlexFixtureDefinition(selectedFixtureId)
  const fixtureGroupPlan = resolveFixtureGroupPlan(selectedFixture, selectedCutoutId)
  const parts = Object.entries(fixtureGroupPlan).map(([cutoutId, fixtureId]) => {
    const typedCutoutId = cutoutId as FlexCutoutId
    const typedFixtureId = fixtureId as FlexDeckFixtureId
    const fixture = getFlexFixtureDefinition(typedFixtureId)
    const partDefinition = registry.getEntityType(getFlexDeckFixtureTypeId(typedFixtureId))
    if (partDefinition == null) {
      throw new Error(`Unknown fixture entity type for ${typedFixtureId}.`)
    }
    return {
      cutoutId: typedCutoutId,
      fixtureId: typedFixtureId,
      fixture,
      anchorId: getFlexCutoutAnchorId(typedCutoutId),
      definition: partDefinition,
    }
  })

  return {
    selectedCutoutId,
    selectedFixtureId,
    parts,
    fixtureGroupPlan,
    fixtureInstanceId: makeFixtureInstanceId(parts),
  }
}

function installFixturePlan(
  world: WorldState,
  actionId: string,
  plan: FixtureInstallPlan,
  _registry: Registry,
  ruleEngine: RuleEngine,
  options: { readonly replacingEntityId?: string }
): ActionResult {
  const targetAnchorIds = plan.parts.map(part => part.anchorId)
  const replacementRoots = options.replacingEntityId == null
    ? []
    : collectFixtureInstanceRootIds(world, options.replacingEntityId)
  const targetOccupants = targetAnchorIds
    .map(anchorId => world.anchors[anchorId]?.occupiedBy)
    .filter((entityId): entityId is string => entityId != null)

  if (options.replacingEntityId == null && targetOccupants.length > 0) {
    const occupiedAnchor = targetAnchorIds.find(anchorId => world.anchors[anchorId]?.occupiedBy != null)
    throw new Error(`${world.anchors[occupiedAnchor ?? '']?.label ?? 'Target cutout'} is already occupied.`)
  }

  const removalRoots = Array.from(new Set([...replacementRoots, ...targetOccupants.flatMap(entityId => collectFixtureInstanceRootIds(world, entityId))]))
  removalRoots.forEach(entityId => {
    const entity = world.entities[entityId]
    if (entity?.locked === true) throw new Error(`${entity.label} is locked.`)
  })

  const detachedWorld = removalRoots.reduce(
    (currentWorld, entityId) => removeEntityTree(currentWorld, entityId),
    world
  )

  let nextWorld = detachedWorld
  plan.parts.forEach(part => {
    const anchor = nextWorld.anchors[part.anchorId]
    if (anchor == null) throw new Error(`Unknown anchor ${part.anchorId}.`)
    if (anchor.occupiedBy != null) throw new Error(`${anchor.label} is already occupied.`)
    const entity = makeFixtureEntityForPart(part, anchor, plan)
    const ruleResult = ruleEngine.canPlace(nextWorld, entity, anchor.id)
    if (!ruleResult.ok) throw new Error(ruleResult.reason ?? 'Placement is not allowed.')
    nextWorld = attachEntityToAnchor(nextWorld, entity, anchor.id, {
      createAnchorsForEntity: makeAnchorsForEntity,
    })
  })

  const selectedPart = plan.parts.find(part => part.cutoutId === plan.selectedCutoutId && part.fixtureId === plan.selectedFixtureId) ?? plan.parts[0]
  const selectedEntityId = selectedPart == null
    ? undefined
    : getFlexDeckFixtureEntityId(selectedPart.cutoutId, selectedPart.fixtureId)

  return {
    world: {
      ...nextWorld,
      selection: {
        selectedEntityId,
      },
    },
    presentation: selectedEntityId == null
      ? undefined
      : {
          id: `present:${actionId}`,
          steps: [
            {
              kind: 'highlight-entity' as const,
              entityId: selectedEntityId,
              mode: 'selection' as const,
              durationMs: 400,
            },
          ],
        },
  }
}

function installToolMountPlan(
  world: WorldState,
  actionId: string,
  definition: EntityTypeDefinition,
  plan: FlexToolMountPlan,
  ruleEngine: RuleEngine,
  options: { readonly replacingEntityId?: string }
): ActionResult {
  const targetAnchorIds = plan.occupiedAnchorIds
  const targetOccupants = clearFlexToolMountOccupants(world, targetAnchorIds)
  const replacementRoots = options.replacingEntityId == null
    ? []
    : collectToolMountRootIds(world, options.replacingEntityId)
  const removalRoots = Array.from(new Set([...targetOccupants, ...replacementRoots]))
  removalRoots.forEach(entityId => {
    const entity = world.entities[entityId]
    if (entity?.locked === true) throw new Error(`${entity.label} is locked.`)
  })

  const detachedWorld = removalRoots.reduce(
    (currentWorld, entityId) => removeEntityTree(currentWorld, entityId),
    world
  )
  const primaryAnchor = detachedWorld.anchors[plan.primaryAnchorId]
  if (primaryAnchor == null) throw new Error(`Unknown anchor ${plan.primaryAnchorId}.`)

  const entity = makeToolMountEntity(definition, primaryAnchor, plan)
  const ruleResult = ruleEngine.canPlace(detachedWorld, entity, primaryAnchor.id)
  if (!ruleResult.ok) throw new Error(ruleResult.reason ?? 'Placement is not allowed.')

  const attachedWorld = attachEntityToAnchor(detachedWorld, entity, primaryAnchor.id, {
    createAnchorsForEntity: makeAnchorsForEntity,
  })
  const occupiedAnchors = Object.fromEntries(
    plan.occupiedAnchorIds.map(anchorId => {
      const anchor = attachedWorld.anchors[anchorId]
      if (anchor == null) throw new Error(`Unknown anchor ${anchorId}.`)
      return [anchorId, { ...anchor, occupiedBy: entity.id }]
    })
  )
  const nextWorld: WorldState = {
    ...attachedWorld,
    anchors: {
      ...attachedWorld.anchors,
      ...occupiedAnchors,
    },
  }

  return {
    world: {
      ...nextWorld,
      selection: {
        selectedEntityId: entity.id,
      },
    },
    presentation: {
      id: `present:${actionId}`,
      steps: [
        {
          kind: 'highlight-entity' as const,
          entityId: entity.id,
          mode: 'selection' as const,
          durationMs: 400,
        },
      ],
    },
  }
}

function makeFixtureEntityForPart(
  part: FixtureInstallPart,
  anchor: Anchor,
  plan: FixtureInstallPlan
): Entity {
  const defaultBounds = part.definition.defaultBounds
  return {
    id: getFlexDeckFixtureEntityId(part.cutoutId, part.fixtureId),
    kind: part.definition.kind,
    typeId: part.definition.id,
    label: `${part.definition.label} ${part.cutoutId.replace('cutout', '')}`,
    enabled: true,
    parentId: anchor.ownerId,
    anchorId: anchor.id,
    transform: {
      frame: 'local-mm',
      position: { x: 0, y: 0, z: 0 },
    },
    bounds: {
      center: { x: defaultBounds.x / 2, y: defaultBounds.y / 2, z: defaultBounds.z / 2 },
      size: defaultBounds,
    },
    state: makeFixtureEntityState(part, plan),
    capabilities: part.definition.capabilities.map(kind => ({ kind })),
    assetKey: part.definition.assetKey,
  }
}

function makeFixtureEntityState(part: FixtureInstallPart, plan: FixtureInstallPlan): Record<string, unknown> {
  return {
    cutoutId: part.cutoutId,
    fixtureId: part.fixture.id,
    providesAddressableAreas: part.fixture.providesAddressableAreas[part.cutoutId] ?? [],
    expectOpentronsModuleSerialNumber: part.fixture.expectOpentronsModuleSerialNumber,
    fixtureGroup: part.fixture.fixtureGroup,
    fixtureGroupPlan: plan.fixtureGroupPlan,
    fixtureInstanceId: plan.fixtureInstanceId,
    fixtureRole: getFixtureRole(part, plan),
    source: part.fixture.source,
  }
}

function resolveFixtureGroupPlan(
  fixture: FlexDeckFixtureDefinition,
  selectedCutoutId: FlexCutoutId
): Record<string, string> {
  const groupsForCutout = fixture.fixtureGroup[selectedCutoutId] ?? []
  const matchingGroup = groupsForCutout.find(group => group[selectedCutoutId] === fixture.id)
  if (matchingGroup != null) return { ...matchingGroup }
  return { [selectedCutoutId]: fixture.id }
}

function makeFixtureInstanceId(parts: readonly FixtureInstallPart[]): string {
  if (parts.length === 1) {
    const [part] = parts
    return part == null ? 'fixture-instance:empty' : getFlexDeckFixtureEntityId(part.cutoutId, part.fixtureId)
  }
  return `fixture-group:${parts.map(part => `${part.cutoutId}:${part.fixtureId}`).sort().join('+')}`
}

function getFixtureRole(part: FixtureInstallPart, plan: FixtureInstallPlan): string {
  if (plan.parts.length === 1) return 'primary'
  if (part.fixtureId.toLowerCase().includes('rear')) return 'rear'
  if (part.fixtureId.toLowerCase().includes('front')) return 'front'
  return part.cutoutId === plan.selectedCutoutId ? 'primary' : 'secondary'
}

function collectFixtureInstanceRootIds(world: WorldState, entityId: string): string[] {
  const entity = world.entities[entityId]
  if (entity == null) return []
  const fixtureInstanceId = typeof entity.state?.fixtureInstanceId === 'string'
    ? entity.state.fixtureInstanceId
    : null
  if (fixtureInstanceId == null) return [entity.id]
  const related = Object.values(world.entities)
    .filter(candidate => candidate.state?.fixtureInstanceId === fixtureInstanceId)
    .filter(candidate => candidate.kind === 'deck-fixture' || candidate.kind === 'module')
    .map(candidate => candidate.id)
  return related.length === 0 ? [entity.id] : related
}

function collectToolMountRootIds(world: WorldState, entityId: string): string[] {
  const entity = world.entities[entityId]
  if (entity == null) return []
  if (isFlex96ChannelPipetteType(entity.typeId)) {
    return clearFlexToolMountOccupants(world, getFlexToolOccupiedAnchorIds(entity))
  }
  return [entity.id]
}

function makeStackAnchors(entity: Entity): readonly Anchor[] {
  const accepts = getStackTopAcceptedKinds(entity)
  if (accepts.length === 0) {
    return []
  }
  const height = entity.bounds?.size.z ?? 20
  return [{
    id: `stack:${entity.id}`,
    ownerId: entity.id,
    kind: 'stack-top',
    label: `${entity.label} top`,
    accepts,
    transform: {
      frame: 'local-mm',
      position: {
        x: 0,
        y: 0,
        z: height,
      },
    },
  }]
}

function getStackTopAcceptedKinds(entity: Entity): Anchor['accepts'] {
  if (entity.kind === 'module') return ['adapter', 'labware', 'tiprack']
  if (entity.kind === 'adapter') return ['labware', 'tiprack']
  if (entity.kind === 'labware' || entity.kind === 'tiprack') return ['lid']
  return []
}
