import type { EntityKind, EntityTypeDefinition, Vector3 } from '../../kernel'
import { GENERATED_LABWARE_IMAGE_MANIFEST } from './generatedLabwareImageManifest'
import { GENERATED_LABWARE_DEFINITION_MANIFEST } from './generatedLabwareManifest'
import { getFlexLabwareAssetKey } from './flexLabwareModelManifest'
import type { OfficialLabwareDefinition, OfficialWellDefinition } from './officialLabwareTypes'

export type FlexLabwareCategory =
  | 'adapter'
  | 'lid'
  | 'tipRack'
  | 'wellPlate'
  | 'reservoir'
  | 'tubeRack'
  | 'aluminumBlock'
  | 'trash'
  | 'other'

export interface FlexOfficialLabwareDefinition {
  readonly uri: string
  readonly sourcePath: string
  readonly entityTypeId: string
  readonly kind: EntityKind
  readonly category: FlexLabwareCategory
  readonly label: string
  readonly loadName: string
  readonly namespace: string
  readonly version: number
  readonly schemaVersion: number
  readonly displayCategory: string
  readonly dimensions: Vector3
  readonly wellCount: number
  readonly wellNames: readonly string[]
  readonly firstWell?: FlexOfficialWellSummary
  readonly tipLength?: number
  readonly stackLimit: number
  readonly allowedRoles: readonly string[]
  readonly quirks: readonly string[]
  readonly compatibleParentLabware: readonly string[]
  readonly stackingOffsetWithLabware: Readonly<Record<string, Vector3>>
  readonly stackingOffsetWithModule: Readonly<Record<string, Vector3>>
  readonly imageUrls: readonly string[]
  readonly source: 'opentrons-shared-data'
}

export interface FlexOfficialWellSummary {
  readonly name: string
  readonly position: Vector3
  readonly depth: number
  readonly totalLiquidVolume: number
  readonly shape: string
  readonly diameter?: number
}

export function makeFlexOfficialLabwareEntityState(
  labware: FlexOfficialLabwareDefinition,
  officialTypeId?: string
): Record<string, unknown> {
  return {
    source: labware.source,
    labwareUri: labware.uri,
    officialTypeId: officialTypeId ?? labware.entityTypeId,
    loadName: labware.loadName,
    namespace: labware.namespace,
    version: labware.version,
    schemaVersion: labware.schemaVersion,
    displayCategory: labware.displayCategory,
    wellCount: labware.wellCount,
    wellNames: labware.wellNames,
    firstWell: labware.firstWell,
    tipLength: labware.tipLength,
    stackLimit: labware.stackLimit,
    allowedRoles: labware.allowedRoles,
    quirks: labware.quirks,
    compatibleParentLabware: labware.compatibleParentLabware,
    stackingOffsetWithLabware: labware.stackingOffsetWithLabware,
    stackingOffsetWithModule: labware.stackingOffsetWithModule,
  }
}

export const FLEX_OFFICIAL_LABWARE = Object.fromEntries(
  GENERATED_LABWARE_DEFINITION_MANIFEST
    .map(entry => normalizeOfficialLabware(entry.definition as OfficialLabwareDefinition, entry.path))
    .filter((definition): definition is FlexOfficialLabwareDefinition => definition != null)
    .map(definition => [definition.uri, definition])
) as Record<string, FlexOfficialLabwareDefinition>

export const FLEX_OFFICIAL_LABWARE_ENTITY_TYPES = Object.values(FLEX_OFFICIAL_LABWARE)
  .map(toEntityTypeDefinition)

export function getFlexOfficialLabwareDefinitionByEntityType(
  entityTypeId: string
): FlexOfficialLabwareDefinition | null {
  return Object.values(FLEX_OFFICIAL_LABWARE)
    .find(definition => definition.entityTypeId === entityTypeId) ?? null
}

export function getFlexOfficialLabwareDefinitionForEntityTypeDefinition(
  definition: EntityTypeDefinition
): FlexOfficialLabwareDefinition | null {
  const direct = getFlexOfficialLabwareDefinitionByEntityType(definition.id)
  if (direct != null) return direct
  const officialTypeTag = definition.tags?.find(tag => tag.startsWith('officialType:'))
  const officialTypeId = officialTypeTag?.slice('officialType:'.length)
  return officialTypeId == null ? null : getFlexOfficialLabwareDefinitionByEntityType(officialTypeId)
}

export function getFlexOfficialLabwareDefinitionByLoadName(
  loadName: string
): FlexOfficialLabwareDefinition | null {
  return Object.values(FLEX_OFFICIAL_LABWARE)
    .filter(definition => definition.loadName === loadName)
    .sort((a, b) => b.version - a.version)[0] ?? null
}

function normalizeOfficialLabware(
  definition: OfficialLabwareDefinition,
  sourcePath: string
): FlexOfficialLabwareDefinition | null {
  if (definition.schemaVersion !== 2 && definition.schemaVersion !== 3) return null
  if (definition.parameters?.loadName == null || definition.metadata?.displayName == null) return null

  const uri = `${definition.namespace}/${definition.parameters.loadName}/${definition.version}`
  const wellNames = Object.keys(definition.wells)
  const firstWellName = wellNames[0]
  const firstWell = firstWellName == null
    ? undefined
    : summarizeWell(firstWellName, definition.wells[firstWellName])

  return {
    uri,
    sourcePath,
    entityTypeId: `official.labware.${definition.namespace}.${definition.parameters.loadName}.v${definition.version}`,
    kind: inferEntityKind(definition),
    category: inferCategory(definition),
    label: definition.metadata.displayName,
    loadName: definition.parameters.loadName,
    namespace: definition.namespace,
    version: definition.version,
    schemaVersion: definition.schemaVersion,
    displayCategory: definition.metadata.displayCategory,
    dimensions: getDefinitionDimensions(definition),
    wellCount: wellNames.length,
    wellNames,
    firstWell,
    tipLength: definition.parameters.tipLength,
    stackLimit: definition.stackLimit ?? 1,
    allowedRoles: definition.allowedRoles ?? [],
    quirks: definition.parameters.quirks ?? [],
    compatibleParentLabware: definition.compatibleParentLabware ?? [],
    stackingOffsetWithLabware: definition.stackingOffsetWithLabware ?? {},
    stackingOffsetWithModule: definition.stackingOffsetWithModule ?? {},
    imageUrls: getLabwareImageUrls(definition.parameters.loadName),
    source: 'opentrons-shared-data',
  }
}

function getDefinitionDimensions(definition: OfficialLabwareDefinition): Vector3 {
  if (definition.dimensions != null) {
    return {
      x: definition.dimensions.xDimension,
      y: definition.dimensions.yDimension,
      z: definition.dimensions.zDimension,
    }
  }
  const total = definition.extents?.total
  if (total != null) {
    return {
      x: Math.abs(total.frontRightTop.x - total.backLeftBottom.x),
      y: Math.abs(total.frontRightTop.y - total.backLeftBottom.y),
      z: Math.abs(total.frontRightTop.z - total.backLeftBottom.z),
    }
  }
  return { x: 127.75, y: 85.48, z: 20 }
}

function summarizeWell(name: string, well: OfficialWellDefinition | undefined): FlexOfficialWellSummary | undefined {
  if (well == null) return undefined
  return {
    name,
    position: {
      x: well.x,
      y: well.y,
      z: well.z,
    },
    depth: well.depth,
    totalLiquidVolume: well.totalLiquidVolume,
    shape: well.shape,
    diameter: well.diameter,
  }
}

function inferEntityKind(definition: OfficialLabwareDefinition): EntityKind {
  if (definition.allowedRoles?.includes('lid') === true) return 'lid'
  if (definition.allowedRoles?.includes('adapter') === true) return 'adapter'
  if (definition.parameters.isTiprack) return 'tiprack'
  return 'labware'
}

function inferCategory(definition: OfficialLabwareDefinition): FlexLabwareCategory {
  if (definition.allowedRoles?.includes('adapter') === true) return 'adapter'
  if (definition.allowedRoles?.includes('lid') === true) return 'lid'
  switch (definition.metadata.displayCategory) {
    case 'tipRack':
    case 'wellPlate':
    case 'reservoir':
    case 'tubeRack':
    case 'aluminumBlock':
    case 'trash':
      return definition.metadata.displayCategory
    default:
      return 'other'
  }
}

function toEntityTypeDefinition(definition: FlexOfficialLabwareDefinition): EntityTypeDefinition {
  return {
    id: definition.entityTypeId,
    kind: definition.kind,
    label: definition.label,
    category: definition.category,
    assetKey: getFlexLabwareAssetKey(definition.loadName),
    defaultBounds: definition.dimensions,
    defaultColor: getLabwareDefaultColor(definition),
    thumbnailUrl: definition.imageUrls[0],
    capabilities: getLabwareCapabilities(definition),
    tags: [
      'official-labware',
      `uri:${definition.uri}`,
      `loadName:${definition.loadName}`,
      `category:${definition.category}`,
      `displayCategory:${definition.displayCategory}`,
      `schema:${definition.schemaVersion}`,
      `wells:${definition.wellCount}`,
      ...definition.allowedRoles.map(role => `role:${role}`),
      ...definition.quirks.map(quirk => `quirk:${quirk}`),
      ...Object.keys(definition.stackingOffsetWithLabware).map(loadName => `stacksOnLabware:${loadName}`),
      ...Object.keys(definition.stackingOffsetWithModule).map(moduleKey => `stacksOnModule:${moduleKey}`),
      ...definition.compatibleParentLabware.map(loadName => `compatibleParent:${loadName}`),
    ],
  }
}

function getLabwareCapabilities(definition: FlexOfficialLabwareDefinition): EntityTypeDefinition['capabilities'] {
  const capabilities: EntityTypeDefinition['capabilities'][number][] = ['placeable', 'stackable']
  if (definition.kind === 'labware') capabilities.push('liquid-container')
  if (definition.kind === 'tiprack') capabilities.push('liquid-container')
  return capabilities
}

function getLabwareDefaultColor(definition: FlexOfficialLabwareDefinition): string {
  if (definition.kind === 'adapter') return '#64748b'
  if (definition.kind === 'lid') return '#cbd5e1'
  if (definition.kind === 'tiprack') {
    if (definition.loadName.includes('1000ul')) return '#2563eb'
    if (definition.loadName.includes('200ul')) return '#d6a51e'
    if (definition.loadName.includes('50ul')) return '#f8fafc'
    if (definition.loadName.includes('20ul')) return '#16a34a'
    return '#38bdf8'
  }
  if (definition.category === 'reservoir') return '#0ea5e9'
  if (definition.category === 'tubeRack') return '#a78bfa'
  if (definition.category === 'aluminumBlock') return '#94a3b8'
  if (definition.category === 'trash') return '#334155'
  return '#14b8a6'
}

function getLabwareImageUrls(loadName: string): readonly string[] {
  const manifest = GENERATED_LABWARE_IMAGE_MANIFEST as Readonly<Record<string, readonly string[]>>
  return manifest[loadName] ?? []
}
