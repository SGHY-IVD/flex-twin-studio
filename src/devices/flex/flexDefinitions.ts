import type { AssetDefinition, DevicePackage, EntityTypeDefinition } from '../../kernel'
import { GENERATED_HARDWARE_IMAGE_MANIFEST } from './generatedHardwareImageManifest'
import {
  FLEX_DECK_FIXTURES,
  getFlexDeckFixtureTypeId,
} from './flexOfficialGeometry'
import {
  getFixtureDefaultColor,
  getFixtureFallbackSize,
  type FlexDeckFixtureDefinition,
} from './officialDeckAdapter'
import {
  FLEX_OFFICIAL_LABWARE_ENTITY_TYPES,
  getFlexOfficialLabwareDefinitionByEntityType,
} from './officialLabwareAdapter'
import { FLEX_LABWARE_MODEL_ASSETS } from './flexLabwareModelManifest'

const OPENTRONS_GLTF_TO_RENDER_MM = {
  rotation: { x: 90, y: 0, z: 0, order: 'XYZ' as const },
  scale: { x: 1000, y: 1000, z: 1000 },
}

const HARDWARE_IMAGES = GENERATED_HARDWARE_IMAGE_MANIFEST as Readonly<Record<string, string>>

export const FLEX_DEVICE_PACKAGE: DevicePackage = {
  id: 'opentrons-flex',
  label: 'Opentrons Flex',
  defaultWorldFactoryId: 'flex.default.configure',
  entityTypes: [],
}

export const FLEX_ENTITY_TYPES: readonly EntityTypeDefinition[] = [
  ...makeOfficialFixtureEntityTypes(),
  {
    id: 'flex.robot',
    kind: 'device',
    label: 'FLEX body',
    category: 'device',
    assetKey: 'flex.robot.base',
    defaultBounds: { x: 420, y: 340, z: 110 },
    defaultColor: '#9ca8b7',
    thumbnailUrl: HARDWARE_IMAGES['flex.robot'],
    capabilities: ['mountable', 'screen-interactive'],
  },
  {
    id: 'flex.pipette.single',
    kind: 'tool',
    label: 'Single-channel pipette',
    category: 'hardware',
    assetKey: 'flex.tool.pipette.single',
    defaultBounds: { x: 20, y: 20, z: 170 },
    defaultColor: '#273349',
    thumbnailUrl: HARDWARE_IMAGES['flex.pipette.single'],
    capabilities: ['mountable', 'animated-part'],
    tags: ['pipette', 'single-channel', 'channels:1', 'officialName:flex_1channel'],
  },
  {
    id: 'flex.pipette.eight',
    kind: 'tool',
    label: 'Eight-channel pipette',
    category: 'hardware',
    assetKey: 'flex.tool.pipette.eight',
    defaultBounds: { x: 42, y: 20, z: 170 },
    defaultColor: '#273349',
    thumbnailUrl: HARDWARE_IMAGES['flex.pipette.eight'],
    capabilities: ['mountable', 'animated-part'],
    tags: ['pipette', 'eight-channel', 'channels:8', 'officialName:flex_8channel'],
  },
  {
    id: 'flex.pipette.96.p1000',
    kind: 'tool',
    label: 'Flex 96-channel 1000 uL pipette',
    category: 'hardware',
    assetKey: 'flex.tool.pipette.96',
    defaultBounds: { x: 112, y: 58, z: 190 },
    defaultColor: '#273349',
    thumbnailUrl: HARDWARE_IMAGES['flex.pipette.96.p1000'],
    capabilities: ['mountable', 'animated-part'],
    tags: ['pipette', '96-channel', 'channels:96', 'officialName:p1000_96', 'maxVolume:1000'],
  },
  {
    id: 'flex.pipette.96.p200',
    kind: 'tool',
    label: 'Flex 96-channel 200 uL pipette',
    category: 'hardware',
    assetKey: 'flex.tool.pipette.96',
    defaultBounds: { x: 112, y: 58, z: 190 },
    defaultColor: '#273349',
    thumbnailUrl: HARDWARE_IMAGES['flex.pipette.96.p200'],
    capabilities: ['mountable', 'animated-part'],
    tags: ['pipette', '96-channel', 'channels:96', 'officialName:p200_96', 'maxVolume:200'],
  },
  {
    id: 'flex.gripper',
    kind: 'gripper',
    label: 'Flex gripper',
    category: 'hardware',
    assetKey: 'flex.tool.gripper',
    defaultBounds: { x: 34, y: 28, z: 95 },
    defaultColor: '#f97316',
    thumbnailUrl: HARDWARE_IMAGES['flex.gripper'],
    capabilities: ['mountable', 'grippable', 'animated-part'],
  },
  ...FLEX_OFFICIAL_LABWARE_ENTITY_TYPES,
  ...makeLegacyLabwareAliases(),
]

function makeOfficialFixtureEntityTypes(): EntityTypeDefinition[] {
  return Object.values(FLEX_DECK_FIXTURES).map(fixture => ({
    id: getFlexDeckFixtureTypeId(fixture.id),
    kind: getFixtureEntityKind(fixture),
    label: fixture.label,
    category: getFixtureEntityCategory(fixture),
    assetKey: fixture.assetKey,
    defaultBounds: getFixtureFallbackSize(fixture),
    defaultColor: getFixtureDefaultColor(fixture),
    thumbnailUrl: getFixtureThumbnailUrl(fixture),
    capabilities: getFixtureCapabilities(fixture),
    tags: [
      'deck',
      'cutout-fixture',
      `fixture:${fixture.id}`,
      fixture.columnKind,
      fixture.expectOpentronsModuleSerialNumber ? 'module-serial-required' : 'no-module-serial',
      ...Object.values(fixture.providesAddressableAreas).flat().map(areaId => `aa:${areaId}`),
    ],
  }))
}

function getFixtureThumbnailUrl(fixture: FlexDeckFixtureDefinition): string | undefined {
  const typeImage = HARDWARE_IMAGES[getFlexDeckFixtureTypeId(fixture.id)]
  if (typeImage != null) return typeImage
  if (fixture.id.includes('temperatureModule')) return HARDWARE_IMAGES['module.temperature.v2']
  if (fixture.id.includes('heaterShaker')) return HARDWARE_IMAGES['module.heater-shaker.v1']
  if (fixture.id.includes('magneticBlock')) return HARDWARE_IMAGES['module.magnetic-block.v1']
  if (fixture.id.includes('absorbanceReader')) return HARDWARE_IMAGES['module.absorbance-reader.v1']
  if (fixture.id.includes('flexStacker')) return HARDWARE_IMAGES['module.flex-stacker.v1']
  if (fixture.id.includes('vacuumModule')) return HARDWARE_IMAGES['module.vacuum.v1']
  if (fixture.id === 'trashBinAdapter') return HARDWARE_IMAGES['deck-fixture.trash-bin-adapter']
  return undefined
}

function makeLegacyLabwareAliases(): EntityTypeDefinition[] {
  return [
    makeLegacyAlias('adapter.flex.96-tiprack', 'official.labware.opentrons.opentrons_flex_96_tiprack_adapter.v1'),
    makeLegacyAlias('labware.flex.tiprack.200', 'official.labware.opentrons.opentrons_flex_96_tiprack_200ul.v1'),
    makeLegacyAlias('labware.flex.tiprack.1000', 'official.labware.opentrons.opentrons_flex_96_tiprack_1000ul.v1'),
    makeLegacyAlias('labware.nest.96-wellplate', 'official.labware.opentrons.nest_96_wellplate_200ul_flat.v5'),
    makeLegacyAlias('labware.nest.12-reservoir', 'official.labware.opentrons.nest_12_reservoir_15ml.v3'),
  ]
}

function makeLegacyAlias(id: string, officialEntityTypeId: string): EntityTypeDefinition {
  const official = FLEX_OFFICIAL_LABWARE_ENTITY_TYPES.find(definition => definition.id === officialEntityTypeId)
  const officialLabware = getFlexOfficialLabwareDefinitionByEntityType(officialEntityTypeId)
  if (official == null || officialLabware == null) {
    throw new Error(`Missing official labware definition for ${officialEntityTypeId}.`)
  }
  return {
    ...official,
    id,
    tags: [
      ...official.tags ?? [],
      'legacy-alias',
      `officialType:${officialEntityTypeId}`,
      `uri:${officialLabware.uri}`,
    ],
  }
}

function getFixtureEntityKind(fixture: FlexDeckFixtureDefinition): EntityTypeDefinition['kind'] {
  return fixture.expectOpentronsModuleSerialNumber || fixture.columnKind === 'module'
    ? 'module'
    : 'deck-fixture'
}

function getFixtureEntityCategory(fixture: FlexDeckFixtureDefinition): string {
  return getFixtureEntityKind(fixture) === 'module' ? 'module' : 'deck hardware'
}

function getFixtureCapabilities(fixture: FlexDeckFixtureDefinition): EntityTypeDefinition['capabilities'] {
  const capabilities: EntityTypeDefinition['capabilities'][number][] = ['mountable']
  if (getFixtureEntityKind(fixture) === 'module') capabilities.push('placeable', 'stackable')
  if (fixture.id.includes('temperature') || fixture.id.includes('heaterShaker')) capabilities.push('temperature-controllable')
  if (fixture.id.includes('heaterShaker')) capabilities.push('shaker')
  if (fixture.id.includes('magneticBlock')) capabilities.push('magnet')
  return capabilities
}

export const FLEX_ASSETS: readonly AssetDefinition[] = [
  ...FLEX_LABWARE_MODEL_ASSETS,
  {
    key: 'flex.deck.tile.col1',
    label: 'Flex deck tile column 1',
    uri: 'models/deck/flex_deck_tile_col_1.glb',
    rootNodeName: 'FLEX_DECK_TILE_COL_1',
    transform: OPENTRONS_GLTF_TO_RENDER_MM,
    fallback: {
      kind: 'box',
      size: { x: 128, y: 86, z: 8 },
      color: '#5f6f82',
    },
  },
  {
    key: 'flex.deck.tile.col2',
    label: 'Flex deck tile column 2',
    uri: 'models/deck/flex_deck_tile_col_2.glb',
    rootNodeName: 'FLEX_DECK_TILE_COL_2',
    transform: OPENTRONS_GLTF_TO_RENDER_MM,
    fallback: {
      kind: 'box',
      size: { x: 128, y: 86, z: 8 },
      color: '#64748b',
    },
  },
  {
    key: 'flex.deck.tile.col3',
    label: 'Flex deck tile column 3',
    uri: 'models/deck/flex_deck_tile_col_3.glb',
    rootNodeName: 'FLEX_DECK_TILE_COL_3',
    transform: OPENTRONS_GLTF_TO_RENDER_MM,
    fallback: {
      kind: 'box',
      size: { x: 128, y: 86, z: 8 },
      color: '#536579',
    },
  },
  {
    key: 'flex.deck.staging-area-right',
    label: 'Flex staging area right slot',
    uri: 'models/deck/flex_staging_area_right_slot.glb',
    rootNodeName: 'FLEX_STAGING_AREA_RIGHT_SLOT',
    transform: OPENTRONS_GLTF_TO_RENDER_MM,
    fallback: {
      kind: 'box',
      size: { x: 292, y: 86, z: 18 },
      color: '#7c4a24',
    },
  },
  {
    key: 'flex.robot.base',
    label: 'Flex robot base',
    uri: 'models/robots/flex_robot_base.glb',
    rootNodeName: 'FLEX_BODY',
    transform: OPENTRONS_GLTF_TO_RENDER_MM,
    fallback: {
      kind: 'box',
      size: { x: 420, y: 340, z: 110 },
      color: '#9ca8b7',
    },
  },
  {
    key: 'flex.tool.pipette.single',
    label: 'Single-channel pipette',
    uri: 'models/tools/flex_pipette_single.glb',
    rootNodeName: 'PIPETTE_SINGLE_CHANNEL',
    transform: OPENTRONS_GLTF_TO_RENDER_MM,
    fallback: {
      kind: 'box',
      size: { x: 20, y: 20, z: 170 },
      color: '#273349',
    },
  },
  {
    key: 'flex.tool.pipette.eight',
    label: 'Eight-channel pipette',
    uri: 'models/tools/flex_pipette_8ch.glb',
    rootNodeName: 'PIPETTE_EIGHT_CHANNEL',
    transform: OPENTRONS_GLTF_TO_RENDER_MM,
    fallback: {
      kind: 'box',
      size: { x: 42, y: 20, z: 170 },
      color: '#273349',
    },
  },
  {
    key: 'flex.tool.pipette.96',
    label: '96-channel pipette',
    fallback: {
      kind: 'box',
      size: { x: 112, y: 58, z: 190 },
      color: '#273349',
    },
  },
  {
    key: 'flex.tool.gripper',
    label: 'Flex gripper',
    uri: 'models/tools/flex_gripper.glb',
    rootNodeName: 'GRIPPER_FLEX',
    transform: OPENTRONS_GLTF_TO_RENDER_MM,
    fallback: {
      kind: 'box',
      size: { x: 34, y: 28, z: 95 },
      color: '#f97316',
    },
  },
]
