import type { Anchor, CapabilityKind, Entity, WorldState } from '../../kernel'
import {
  FLEX_STANDARD_CUTOUT_IDS,
  getDefaultFixtureIdForCutout,
  getFlexCutoutAnchorId,
  getFlexCutoutOrigin,
  getFlexCutoutProxyBounds,
  getFlexDeckFixtureEntityId,
  getFlexDeckFixtureTypeId,
  getFlexAddressableAreaDefinition,
  getFlexFixtureDefinition,
  getFlexMountHomePosition,
  getAddressableAreaAcceptedKinds,
  type FlexCutoutId,
  type FlexDeckFixtureDefinition,
  type FlexToolMountName,
} from './flexOfficialGeometry'
import { getFixtureFallbackSize } from './officialDeckAdapter'

export function createDefaultFlexWorld(): WorldState {
  const device: Entity = {
    id: 'flex',
    kind: 'device',
    typeId: 'flex.robot',
    label: 'Opentrons Flex',
    enabled: true,
    locked: true,
    transform: {
      frame: 'device-mm',
      position: { x: 0, y: 0, z: 0 },
    },
    capabilities: makeCapabilities(['mountable', 'screen-interactive']),
    assetKey: 'flex.robot.base',
  }

  const entities: Record<string, Entity> = {
    [device.id]: device,
    'pipette-left': makeTool('pipette-left', 'flex.pipette.single', 'Left single-channel pipette', 'mount:left', 'left'),
    'pipette-right': makeTool('pipette-right', 'flex.pipette.eight', 'Right eight-channel pipette', 'mount:right', 'right'),
    'gripper': makeTool('gripper', 'flex.gripper', 'Flex gripper', 'mount:gripper', 'gripper'),
  }
  const anchors: Record<string, Anchor> = {}

  FLEX_STANDARD_CUTOUT_IDS.forEach(cutoutId => {
    const cutoutAnchorId = getFlexCutoutAnchorId(cutoutId)
    anchors[cutoutAnchorId] = makeCutoutAnchor(cutoutId)

    const fixtureId = getDefaultFixtureIdForCutout(cutoutId)
    const fixture = getFlexFixtureDefinition(fixtureId)
    const fixtureEntity = makeDeckFixtureEntity(cutoutId, fixture)
    entities[fixtureEntity.id] = fixtureEntity
    anchors[cutoutAnchorId] = {
      ...anchors[cutoutAnchorId],
      occupiedBy: fixtureEntity.id,
    }
    makeAddressableAreaAnchors(cutoutId, fixture, fixtureEntity.id)
      .forEach(anchor => {
        anchors[anchor.id] = anchor
      })
  })

  anchors['mount:left'] = makeMount('mount:left', 'Left pipette mount', 'left', ['tool'])
  anchors['mount:right'] = makeMount('mount:right', 'Right pipette mount', 'right', ['tool'])
  anchors['mount:gripper'] = makeMount('mount:gripper', 'Gripper mount', 'gripper', ['gripper'])

  anchors['mount:left'] = { ...anchors['mount:left'], occupiedBy: 'pipette-left' }
  anchors['mount:right'] = { ...anchors['mount:right'], occupiedBy: 'pipette-right' }
  anchors['mount:gripper'] = { ...anchors['mount:gripper'], occupiedBy: 'gripper' }

  return {
    schemaVersion: 1,
    id: 'flex-static-config',
    label: 'FLEX static configuration',
    mode: 'configure',
    activeDeviceId: 'flex',
    entities,
    anchors,
  }
}

export function makeAddressableAreaAnchors(
  cutoutId: FlexCutoutId,
  fixture: FlexDeckFixtureDefinition,
  fixtureEntityId: string
): readonly Anchor[] {
  const addressableAreaIds = fixture.providesAddressableAreas[cutoutId] ?? []
  return addressableAreaIds.map(addressableAreaId => {
    const area = getFlexAddressableAreaDefinition(addressableAreaId)
    return {
      id: `aa:${addressableAreaId}`,
      ownerId: fixtureEntityId,
      kind: 'addressable-area',
      label: area.label,
      accepts: getAddressableAreaAcceptedKinds(area.areaType),
      transform: {
        frame: 'local-mm',
        position: area.offsetFromCutoutFixture,
      },
      bounds: area.bounds,
    }
  })
}

function makeCapabilities(kinds: readonly CapabilityKind[]) {
  return kinds.map(kind => ({ kind }))
}

function makeCutoutAnchor(cutoutId: FlexCutoutId): Anchor {
  return {
    id: getFlexCutoutAnchorId(cutoutId),
    ownerId: 'flex',
    kind: 'cutout',
    label: cutoutId.replace('cutout', 'Cutout '),
    accepts: ['deck-fixture', 'module'],
    transform: {
      frame: 'device-mm',
      position: getFlexCutoutOrigin(cutoutId),
    },
    bounds: getFlexCutoutProxyBounds(),
  }
}

function makeDeckFixtureEntity(cutoutId: FlexCutoutId, fixture: FlexDeckFixtureDefinition): Entity {
  const boundsSize = getFixtureFallbackSize(fixture)
  return {
    id: getFlexDeckFixtureEntityId(cutoutId, fixture.id),
    kind: 'deck-fixture',
    typeId: getFlexDeckFixtureTypeId(fixture.id),
    label: `${fixture.label} ${cutoutId.replace('cutout', '')}`,
    enabled: true,
    parentId: 'flex',
    anchorId: getFlexCutoutAnchorId(cutoutId),
    transform: {
      frame: 'local-mm',
      position: { x: 0, y: 0, z: 0 },
    },
    bounds: {
      center: {
        x: boundsSize.x / 2,
        y: boundsSize.y / 2,
        z: boundsSize.z / 2,
      },
      size: boundsSize,
    },
    state: {
      cutoutId,
      fixtureId: fixture.id,
      providesAddressableAreas: fixture.providesAddressableAreas[cutoutId] ?? [],
      expectOpentronsModuleSerialNumber: fixture.expectOpentronsModuleSerialNumber,
      fixtureGroup: fixture.fixtureGroup,
      fixtureGroupPlan: { [cutoutId]: fixture.id },
      fixtureInstanceId: getFlexDeckFixtureEntityId(cutoutId, fixture.id),
      fixtureRole: 'primary',
      source: fixture.source,
    },
    capabilities: makeCapabilities(['mountable']),
    assetKey: fixture.assetKey,
  }
}

function makeTool(
  id: string,
  typeId: string,
  label: string,
  anchorId: string,
  _mountName: FlexToolMountName
): Entity {
  return {
    id,
    kind: typeId === 'flex.gripper' ? 'gripper' : 'tool',
    typeId,
    label,
    enabled: true,
    parentId: 'flex',
    anchorId,
    transform: {
      frame: 'local-mm',
      position: { x: 0, y: 0, z: 0 },
    },
    capabilities: [{ kind: 'mountable' }, { kind: 'animated-part' }],
    assetKey:
      typeId === 'flex.pipette.single'
        ? 'flex.tool.pipette.single'
        : typeId === 'flex.pipette.eight'
          ? 'flex.tool.pipette.eight'
          : typeId === 'flex.pipette.96.p1000' || typeId === 'flex.pipette.96.p200'
            ? 'flex.tool.pipette.96'
            : 'flex.tool.gripper',
  }
}

function makeMount(
  id: string,
  label: string,
  mountName: FlexToolMountName,
  accepts: Anchor['accepts']
): Anchor {
  return {
    id,
    ownerId: 'flex',
    kind: 'hardware-mount',
    label,
    accepts,
    transform: {
      frame: 'device-mm',
      position: getFlexMountHomePosition(mountName),
    },
  }
}
