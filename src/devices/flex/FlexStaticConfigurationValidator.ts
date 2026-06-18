import {
  DeviceConfigurationValidator,
  type Entity,
  type ValidationIssue,
  type WorldState,
} from '../../kernel'
import {
  FLEX_ADDRESSABLE_AREAS,
  FLEX_DECK_FIXTURES,
  canFlexFixtureMountToCutout,
  getFlexCutoutIdFromAnchorId,
  type FlexAddressableAreaName,
  type FlexCutoutId,
  type FlexDeckFixtureId,
} from './flexOfficialGeometry'
import { FLEX_OFFICIAL_LABWARE } from './officialLabwareAdapter'
import { validateFlexLabwarePlacement } from './flexLabwareCompatibility'

export class FlexStaticConfigurationValidator {
  private readonly baseValidator = new DeviceConfigurationValidator()

  validate(world: WorldState): ValidationIssue[] {
    return [
      ...this.baseValidator.validate(world),
      ...validateFlexFixtureEntities(world),
      ...validateFixtureGroups(world),
      ...validateOfficialAddressableAreas(world),
      ...validateOfficialLabwareEntities(world),
    ]
  }
}

function validateFlexFixtureEntities(world: WorldState): ValidationIssue[] {
  const issues: ValidationIssue[] = []
  Object.values(world.entities)
    .filter(entity => entity.kind === 'deck-fixture' || entity.kind === 'module')
    .forEach(entity => {
      const state = readFixtureState(entity)
      if (state == null) return
      const fixture = FLEX_DECK_FIXTURES[state.fixtureId]
      if (fixture == null) {
        issues.push({
          id: `entity.${entity.id}.fixture-definition-missing`,
          severity: 'error',
          title: 'Official cutout fixture definition is missing',
          detail: `${entity.id} references ${state.fixtureId}.`,
          entityId: entity.id,
        })
        return
      }
      if (entity.anchorId == null) return
      const anchorCutoutId = getFlexCutoutIdFromAnchorId(entity.anchorId)
      if (anchorCutoutId == null) return
      if (state.cutoutId !== anchorCutoutId) {
        issues.push({
          id: `entity.${entity.id}.fixture-cutout-mismatch`,
          severity: 'error',
          title: 'Fixture state cutout does not match attached cutout',
          detail: `${entity.id} state points to ${state.cutoutId}, but it is attached to ${anchorCutoutId}.`,
          anchorId: entity.anchorId,
          entityId: entity.id,
        })
      }
      if (!canFlexFixtureMountToCutout(state.fixtureId, anchorCutoutId)) {
        issues.push({
          id: `entity.${entity.id}.fixture-cutout-not-allowed`,
          severity: 'error',
          title: 'Cutout fixture is mounted to an unsupported cutout',
          detail: `${state.fixtureId} cannot mount to ${anchorCutoutId}.`,
          anchorId: entity.anchorId,
          entityId: entity.id,
        })
      }

      const expectedAreas = fixture.providesAddressableAreas[anchorCutoutId] ?? []
      if (!sameStringSet(state.providesAddressableAreas, expectedAreas)) {
        issues.push({
          id: `entity.${entity.id}.fixture-addressable-area-list-mismatch`,
          severity: 'error',
          title: 'Fixture addressable area state does not match official data',
          detail: `${entity.id} should provide ${expectedAreas.join(', ') || 'no addressable areas'}.`,
          anchorId: entity.anchorId,
          entityId: entity.id,
        })
      }
    })
  return issues
}

function validateFixtureGroups(world: WorldState): ValidationIssue[] {
  const issues: ValidationIssue[] = []
  const fixturesByInstance = new Map<string, Entity[]>()
  Object.values(world.entities)
    .filter(entity => entity.kind === 'deck-fixture' || entity.kind === 'module')
    .forEach(entity => {
      const instanceId = typeof entity.state?.fixtureInstanceId === 'string'
        ? entity.state.fixtureInstanceId
        : entity.id
      fixturesByInstance.set(instanceId, [...fixturesByInstance.get(instanceId) ?? [], entity])
    })

  fixturesByInstance.forEach((entities, instanceId) => {
    const referencePlan = readFixtureGroupPlan(entities[0])
    if (referencePlan == null) return
    const expectedPartKeys = Object.entries(referencePlan)
      .map(([cutoutId, fixtureId]) => `${cutoutId}:${fixtureId}`)
      .sort()
    const actualPartKeys = entities
      .map(entity => {
        const state = readFixtureState(entity)
        return state == null ? null : `${state.cutoutId}:${state.fixtureId}`
      })
      .filter((key): key is string => key != null)
      .sort()

    if (!sameStringSet(actualPartKeys, expectedPartKeys)) {
      issues.push({
        id: `fixture-instance.${instanceId}.fixture-group-incomplete`,
        severity: 'error',
        title: 'Fixture group instance is incomplete',
        detail: `${instanceId} should contain ${expectedPartKeys.join(', ')}.`,
        entityId: entities[0]?.id,
      })
    }

    entities.forEach(entity => {
      const entityPlan = readFixtureGroupPlan(entity)
      if (entityPlan == null || !sameRecord(entityPlan, referencePlan)) {
        issues.push({
          id: `entity.${entity.id}.fixture-group-plan-mismatch`,
          severity: 'error',
          title: 'Fixture group plan differs inside the same instance',
          detail: `${entity.id} does not match ${instanceId}.`,
          entityId: entity.id,
        })
      }
    })
  })

  return issues
}

function validateOfficialAddressableAreas(world: WorldState): ValidationIssue[] {
  const issues: ValidationIssue[] = []
  Object.values(world.entities)
    .filter(entity => entity.kind === 'deck-fixture' || entity.kind === 'module')
    .forEach(entity => {
      const state = readFixtureState(entity)
      if (state == null) return
      state.providesAddressableAreas.forEach(addressableAreaId => {
        const officialArea = FLEX_ADDRESSABLE_AREAS[addressableAreaId]
        const anchor = world.anchors[`aa:${addressableAreaId}`]
        if (officialArea == null) {
          issues.push({
            id: `entity.${entity.id}.official-addressable-area-missing`,
            severity: 'error',
            title: 'Fixture references an unknown official addressable area',
            detail: `${addressableAreaId} is not present in the official deck definition.`,
            entityId: entity.id,
          })
          return
        }
        if (anchor == null) {
          issues.push({
            id: `anchor.aa:${addressableAreaId}.missing-for-fixture`,
            severity: 'error',
            title: 'Fixture addressable area anchor is missing',
            detail: `${entity.id} declares ${addressableAreaId}, but the anchor does not exist.`,
            entityId: entity.id,
            anchorId: `aa:${addressableAreaId}`,
          })
          return
        }
        if (anchor.ownerId !== entity.id) {
          issues.push({
            id: `anchor.${anchor.id}.fixture-owner-mismatch`,
            severity: 'error',
            title: 'Addressable area owner does not match fixture',
            detail: `${anchor.id} is owned by ${anchor.ownerId}, but should be owned by ${entity.id}.`,
            entityId: entity.id,
            anchorId: anchor.id,
          })
        }
        if (anchor.kind !== 'addressable-area') {
          issues.push({
            id: `anchor.${anchor.id}.official-area-kind-invalid`,
            severity: 'error',
            title: 'Official addressable area anchor has the wrong kind',
            detail: `${anchor.id} is ${anchor.kind}.`,
            entityId: entity.id,
            anchorId: anchor.id,
          })
        }
      })
    })
  return issues
}

function validateOfficialLabwareEntities(world: WorldState): ValidationIssue[] {
  const issues: ValidationIssue[] = []
  Object.values(world.entities)
    .filter(entity => entity.kind === 'adapter' || entity.kind === 'labware' || entity.kind === 'tiprack' || entity.kind === 'lid')
    .forEach(entity => {
      const labwareUri = entity.state?.labwareUri
      if (labwareUri == null) return
      if (typeof labwareUri !== 'string') {
        issues.push({
          id: `entity.${entity.id}.labware-uri-invalid`,
          severity: 'error',
          title: 'Official labware URI is invalid',
          detail: `${entity.id} has a non-string labwareUri.`,
          entityId: entity.id,
        })
        return
      }
      const definition = FLEX_OFFICIAL_LABWARE[labwareUri]
      if (definition == null) {
        issues.push({
          id: `entity.${entity.id}.labware-definition-missing`,
          severity: 'error',
          title: 'Official labware definition is missing',
          detail: `${entity.id} references ${labwareUri}.`,
          entityId: entity.id,
        })
        return
      }
      if (entity.kind !== definition.kind) {
        issues.push({
          id: `entity.${entity.id}.labware-kind-mismatch`,
          severity: 'error',
          title: 'Labware kind does not match official definition',
          detail: `${labwareUri} is ${definition.kind}, but entity is ${entity.kind}.`,
          entityId: entity.id,
        })
      }
      if (entity.state?.wellCount !== definition.wellCount) {
        issues.push({
          id: `entity.${entity.id}.labware-well-count-mismatch`,
          severity: 'error',
          title: 'Labware well count does not match official definition',
          detail: `${labwareUri} should have ${definition.wellCount} wells.`,
          entityId: entity.id,
        })
      }
      if (entity.bounds?.size != null && !sameVector(entity.bounds.size, definition.dimensions)) {
        issues.push({
          id: `entity.${entity.id}.labware-dimensions-mismatch`,
          severity: 'error',
          title: 'Labware dimensions do not match official definition',
          detail: `${labwareUri} should be ${definition.dimensions.x} x ${definition.dimensions.y} x ${definition.dimensions.z} mm.`,
          entityId: entity.id,
        })
      }
      if (entity.anchorId != null) {
        const placement = validateFlexLabwarePlacement(world, entity.anchorId, entity)
        if (!placement.ok) {
          issues.push({
            id: `entity.${entity.id}.labware-placement-incompatible`,
            severity: placement.severity ?? 'error',
            title: 'Labware placement is incompatible with official data',
            detail: placement.reason ?? `${entity.id} is not compatible with ${entity.anchorId}.`,
            entityId: entity.id,
            anchorId: entity.anchorId,
          })
        }
      }
    })
  return issues
}

interface FixtureEntityState {
  readonly cutoutId: FlexCutoutId
  readonly fixtureId: FlexDeckFixtureId
  readonly providesAddressableAreas: readonly FlexAddressableAreaName[]
}

function readFixtureState(entity: Entity): FixtureEntityState | null {
  const cutoutId = entity.state?.cutoutId
  const fixtureId = entity.state?.fixtureId
  const providesAddressableAreas = entity.state?.providesAddressableAreas
  if (
    !isFlexCutoutId(cutoutId) ||
    typeof fixtureId !== 'string' ||
    !Array.isArray(providesAddressableAreas)
  ) {
    return null
  }
  return {
    cutoutId,
    fixtureId,
    providesAddressableAreas: providesAddressableAreas.filter((area): area is string => typeof area === 'string'),
  }
}

function isFlexCutoutId(value: unknown): value is FlexCutoutId {
  return typeof value === 'string' && value.startsWith('cutout')
}

function readFixtureGroupPlan(entity: Entity | undefined): Record<string, string> | null {
  const plan = entity?.state?.fixtureGroupPlan
  if (plan == null || typeof plan !== 'object' || Array.isArray(plan)) return null
  const entries = Object.entries(plan)
    .filter((entry): entry is [string, string] => typeof entry[1] === 'string')
  return entries.length === 0 ? null : Object.fromEntries(entries)
}

function sameStringSet(a: readonly string[], b: readonly string[]): boolean {
  if (a.length !== b.length) return false
  const bSet = new Set(b)
  return a.every(value => bSet.has(value))
}

function sameRecord(a: Record<string, string>, b: Record<string, string>): boolean {
  const aEntries = Object.entries(a).sort()
  const bEntries = Object.entries(b).sort()
  return aEntries.length === bEntries.length &&
    aEntries.every(([key, value], index) => bEntries[index]?.[0] === key && bEntries[index]?.[1] === value)
}

function sameVector(
  a: { readonly x: number; readonly y: number; readonly z: number },
  b: { readonly x: number; readonly y: number; readonly z: number }
): boolean {
  return a.x === b.x && a.y === b.y && a.z === b.z
}
