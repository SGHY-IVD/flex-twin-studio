import type { ConfigurationMode, InspectableTargetInfo, InteractionTarget, WorldState } from '../../kernel'

export interface UiState {
  readonly hoveredTarget: InteractionTarget
  readonly selectedTarget: InteractionTarget
  readonly activeHud:
    | { readonly kind: 'anchor'; readonly anchorId: string }
    | { readonly kind: 'entity'; readonly entityId: string }
    | { readonly kind: 'well'; readonly labwareId: string; readonly wellName: string }
    | { readonly kind: 'screen-region'; readonly screenId: string; readonly regionId: string }
    | null
  readonly configurationMode: ConfigurationMode
  readonly statusMessage?: string
  readonly debugProxyMode: 'auto' | 'visible' | 'hidden'
}

export function createInitialUiState(): UiState {
  return {
    hoveredTarget: { kind: 'empty' },
    selectedTarget: { kind: 'empty' },
    activeHud: null,
    configurationMode: 'consumable-setup',
    statusMessage: undefined,
    debugProxyMode: 'auto',
  }
}

export function resolveInspectableTarget(
  world: WorldState,
  info: InspectableTargetInfo | null
): InteractionTarget {
  if (info == null) return { kind: 'empty' }
  const surfaceEntityId = info.sourceEntityId ?? info.id
  if (
    info.surface?.regionRole === 'screen' &&
    world.entities[surfaceEntityId] != null
  ) {
    return {
      kind: 'screen-region',
      screenId: surfaceEntityId,
      regionId: info.surface.regionId ?? info.surface.materialName ?? 'screen',
    }
  }
  if (
    info.surface?.regionRole === 'well' &&
    world.entities[surfaceEntityId] != null &&
    info.surface.regionId != null
  ) {
    return {
      kind: 'well',
      labwareId: surfaceEntityId,
      wellName: info.surface.regionId.toUpperCase(),
    }
  }
  if (world.entities[info.id] != null) return { kind: 'entity', entityId: info.id }
  if (world.anchors[info.id] != null) return { kind: 'anchor', anchorId: info.id }
  if (info.sourceEntityId != null && world.entities[info.sourceEntityId] != null) {
    return { kind: 'entity', entityId: info.sourceEntityId }
  }
  return { kind: 'empty' }
}

export function getTargetId(target: InteractionTarget): string | null {
  if (target.kind === 'entity') return target.entityId
  if (target.kind === 'anchor') return target.anchorId
  if (target.kind === 'well') return `${target.labwareId}:${target.wellName}`
  if (target.kind === 'screen-region') return `${target.screenId}:${target.regionId}`
  if (target.kind === 'command') return target.commandId
  return null
}

export function getActionTargetId(target: InteractionTarget, world: WorldState): string | undefined {
  if (target.kind === 'entity') return target.entityId
  if (target.kind === 'anchor') return target.anchorId
  if (target.kind === 'well') return target.labwareId
  if (target.kind === 'screen-region') return target.screenId
  if (target.kind === 'command') return target.sourceId
  return world.selection?.selectedEntityId
}

export function getSelectedAnchorId(uiState: UiState, world: WorldState): string | null {
  return uiState.selectedTarget.kind === 'anchor' && world.anchors[uiState.selectedTarget.anchorId] != null
    ? uiState.selectedTarget.anchorId
    : null
}

export function getSelectedPanelTargetId(uiState: UiState): string | null {
  if (uiState.selectedTarget.kind === 'anchor') return uiState.selectedTarget.anchorId
  if (uiState.selectedTarget.kind === 'entity') return uiState.selectedTarget.entityId
  if (uiState.activeHud?.kind === 'entity') return uiState.activeHud.entityId
  if (uiState.activeHud?.kind === 'anchor') return uiState.activeHud.anchorId
  return null
}

export function hudForTarget(target: InteractionTarget): UiState['activeHud'] {
  if (target.kind === 'entity') return { kind: 'entity', entityId: target.entityId }
  if (target.kind === 'anchor') return { kind: 'anchor', anchorId: target.anchorId }
  if (target.kind === 'well') {
    return { kind: 'well', labwareId: target.labwareId, wellName: target.wellName }
  }
  if (target.kind === 'screen-region') {
    return { kind: 'screen-region', screenId: target.screenId, regionId: target.regionId }
  }
  return null
}
