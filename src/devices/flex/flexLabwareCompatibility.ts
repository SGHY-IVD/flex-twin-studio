import type { Anchor, Entity, RuleResult, WorldState } from '../../kernel'
import {
  getFlexOfficialLabwareDefinitionByEntityType,
  type FlexOfficialLabwareDefinition,
} from './officialLabwareAdapter'
import {
  FLEX_MODULE_COMPATIBLE_LABWARE_ALLOWLIST,
  FLEX_MODULE_RECOMMENDED_LABWARE,
  PLATE_READER_MAX_LABWARE_Z_MM,
  type FlexModuleCompatibilityKey,
} from './flexOfficialModuleLabwareRules'

export interface FlexLabwareCompatibilityResult {
  readonly compatible: boolean
  readonly recommended: boolean
  readonly reason?: string
  readonly source:
    | 'opentrons-labware-json'
    | 'opentrons-protocol-designer'
    | 'opentrons-protocol-designer-special-case'
    | 'generic-deck'
    | 'unknown-definition'
}

export function validateFlexLabwarePlacement(
  world: WorldState,
  anchorId: string,
  entity: Entity
): RuleResult {
  const labware = getFlexOfficialLabwareForEntity(entity)
  if (labware == null) return { ok: true }
  const result = evaluateFlexLabwareCompatibility(world, anchorId, labware)
  return result.compatible
    ? { ok: true }
    : { ok: false, reason: result.reason ?? 'Labware is not compatible with this placement.', severity: 'error' }
}

export function evaluateFlexLabwareCompatibility(
  world: WorldState,
  anchorId: string,
  labware: FlexOfficialLabwareDefinition
): FlexLabwareCompatibilityResult {
  const anchor = world.anchors[anchorId]
  if (anchor == null) {
    return incompatible('Anchor does not exist.', 'unknown-definition')
  }

  if (anchor.kind === 'addressable-area') {
    return evaluateAddressableAreaCompatibility(world, anchor, labware)
  }
  if (anchor.kind === 'stack-top') {
    return evaluateStackCompatibility(world, anchor, labware)
  }
  return compatible(false, 'generic-deck')
}

export function getFlexOfficialLabwareForEntity(entity: Entity): FlexOfficialLabwareDefinition | null {
  const labware = getFlexOfficialLabwareDefinitionByEntityType(entity.typeId)
  if (labware != null) return labware
  const officialTypeTag = entity.state?.officialTypeId
  return typeof officialTypeTag === 'string'
    ? getFlexOfficialLabwareDefinitionByEntityType(officialTypeTag)
    : null
}

export function getFlexModuleCompatibilityKey(entity: Entity | undefined): FlexModuleCompatibilityKey | null {
  if (entity == null || entity.kind !== 'module') return null
  const fixtureId = getFlexModuleFixtureId(entity)
  if (fixtureId.includes('temperatureModule')) return 'temperatureModuleType'
  if (fixtureId.includes('heaterShaker')) return 'heaterShakerModuleType'
  if (fixtureId.includes('magneticBlock')) return 'magneticBlockType'
  if (fixtureId.includes('thermocycler')) return 'thermocyclerModuleType'
  if (fixtureId.includes('absorbanceReader')) return 'absorbanceReaderType'
  if (fixtureId.includes('flexStacker')) return 'flexStackerModuleType'
  if (fixtureId.includes('vacuumModule')) return 'vacuumModuleType'
  if (fixtureId.includes('magneticModule')) return 'magneticModuleType'
  return null
}

function getFlexModuleFixtureId(entity: Entity): string {
  return typeof entity.state?.fixtureId === 'string' ? entity.state.fixtureId : entity.typeId
}

function evaluateAddressableAreaCompatibility(
  world: WorldState,
  anchor: Anchor,
  labware: FlexOfficialLabwareDefinition
): FlexLabwareCompatibilityResult {
  const owner = world.entities[anchor.ownerId]
  if (owner?.kind !== 'module') {
    if (labware.kind === 'lid') {
      return incompatible('Lids must stack on compatible labware.', 'opentrons-labware-json')
    }
    return compatible(false, 'generic-deck')
  }
  return evaluateModuleCompatibility(owner, labware)
}

function evaluateStackCompatibility(
  world: WorldState,
  anchor: Anchor,
  child: FlexOfficialLabwareDefinition
): FlexLabwareCompatibilityResult {
  const parent = world.entities[anchor.ownerId]
  if (parent == null) return incompatible('Stack parent is missing.', 'unknown-definition')
  const parentLabware = getFlexOfficialLabwareForEntity(parent)

  if (parent.kind === 'module') return evaluateModuleCompatibility(parent, child)
  if (parentLabware == null) return compatible(false, 'unknown-definition')

  if (parentLabware.kind === 'adapter') {
    if (child.kind === 'adapter' || child.kind === 'lid') {
      return incompatible(`${child.label} cannot stack on adapter ${parentLabware.label}.`, 'opentrons-labware-json')
    }
    return childCanStackOnLabware(child, parentLabware)
      ? compatible(false, 'opentrons-labware-json')
      : incompatible(`${child.label} is not listed as compatible with ${parentLabware.label}.`, 'opentrons-labware-json')
  }

  if (parentLabware.kind === 'labware' || parentLabware.kind === 'tiprack') {
    if (child.kind !== 'lid') {
      return incompatible('Only compatible lids can stack on labware or tip racks.', 'opentrons-labware-json')
    }
    return childCanStackOnLabware(child, parentLabware)
      ? compatible(false, 'opentrons-labware-json')
      : incompatible(`${child.label} is not a compatible lid for ${parentLabware.label}.`, 'opentrons-labware-json')
  }

  return incompatible(`Cannot stack on ${parentLabware.label}.`, 'opentrons-labware-json')
}

function evaluateModuleCompatibility(moduleEntity: Entity, labware: FlexOfficialLabwareDefinition): FlexLabwareCompatibilityResult {
  if (labware.kind === 'lid') {
    return incompatible('Lids must stack on compatible labware, not directly on modules.', 'opentrons-labware-json')
  }

  const moduleKey = getFlexModuleCompatibilityKey(moduleEntity)
  if (moduleKey == null) return compatible(false, 'unknown-definition')
  const fixtureId = getFlexModuleFixtureId(moduleEntity)
  const recommended = isRecommendedForModule(moduleKey, labware)
  if (labware.stackingOffsetWithModule[fixtureId] != null) return compatible(recommended, 'opentrons-labware-json')
  if (labware.stackingOffsetWithModule[moduleKey] != null) return compatible(recommended, 'opentrons-labware-json')
  if (moduleKey === 'absorbanceReaderType') {
    return labware.wellCount === 96 && labware.kind === 'labware' && labware.dimensions.z <= PLATE_READER_MAX_LABWARE_Z_MM
      ? compatible(recommended, 'opentrons-protocol-designer-special-case')
      : incompatible(`${labware.label} is not compatible with the absorbance reader.`, 'opentrons-protocol-designer-special-case')
  }
  if (moduleKey === 'flexStackerModuleType') {
    return FLEX_MODULE_COMPATIBLE_LABWARE_ALLOWLIST.flexStackerModuleType.includes(labware.loadName) ||
      labware.category === 'wellPlate' ||
      labware.category === 'reservoir'
      ? compatible(recommended, 'opentrons-protocol-designer-special-case')
      : incompatible(`${labware.label} is not compatible with the Flex Stacker.`, 'opentrons-protocol-designer-special-case')
  }
  if (moduleKey === 'vacuumModuleType' || moduleKey === 'vacuumModuleTypeWithLabware') {
    return FLEX_MODULE_COMPATIBLE_LABWARE_ALLOWLIST[moduleKey].includes(labware.loadName) || labware.category === 'wellPlate'
      ? compatible(recommended, 'opentrons-protocol-designer-special-case')
      : incompatible(`${labware.label} is not compatible with the vacuum module.`, 'opentrons-protocol-designer-special-case')
  }
  return FLEX_MODULE_COMPATIBLE_LABWARE_ALLOWLIST[moduleKey].includes(labware.loadName)
    ? compatible(recommended, 'opentrons-protocol-designer')
    : incompatible(`${labware.label} is not compatible with ${moduleEntity.label}.`, 'opentrons-protocol-designer')
}

function childCanStackOnLabware(
  child: FlexOfficialLabwareDefinition,
  parent: FlexOfficialLabwareDefinition
): boolean {
  if (child.compatibleParentLabware.length > 0 && !child.compatibleParentLabware.includes(parent.loadName)) {
    return false
  }
  if (child.stackingOffsetWithLabware[parent.loadName] != null) return true
  if (child.stackingOffsetWithLabware.default != null && child.compatibleParentLabware.length === 0) return true
  return false
}

function isRecommendedForModule(
  moduleKey: FlexModuleCompatibilityKey,
  labware: FlexOfficialLabwareDefinition
): boolean {
  return FLEX_MODULE_RECOMMENDED_LABWARE[moduleKey].includes(labware.loadName)
}

function compatible(
  recommended: boolean,
  source: FlexLabwareCompatibilityResult['source']
): FlexLabwareCompatibilityResult {
  return { compatible: true, recommended, source }
}

function incompatible(
  reason: string,
  source: FlexLabwareCompatibilityResult['source']
): FlexLabwareCompatibilityResult {
  return { compatible: false, recommended: false, reason, source }
}
