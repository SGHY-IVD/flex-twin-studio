import type { Action, UserIntent, WorldState } from '../../kernel'
import { InteractionPolicySystem } from './InteractionPolicySystem'
import {
  createInitialUiState,
  getActionTargetId,
  getSelectedAnchorId,
  hudForTarget,
  type UiState,
} from './InteractionSystem'

export interface IntentActionFactory {
  selectTarget(targetId?: string): Action
  placeEntity(entityTypeId: string, anchorId: string): Action
  replaceEntity?(entityId: string, entityTypeId: string): Action
  removeEntity(entityId: string): Action
  runCommand?(commandId: string, sourceId?: string): Action | null
}

export interface IntentDispatchResult {
  readonly uiState: UiState
  readonly actions: readonly Action[]
}

export function dispatchUserIntent(
  uiState: UiState = createInitialUiState(),
  world: WorldState,
  intent: UserIntent,
  actionFactory: IntentActionFactory,
  policySystem?: InteractionPolicySystem
): IntentDispatchResult {
  if (intent.kind === 'hover-target') {
    return {
      uiState: {
        ...uiState,
        hoveredTarget: intent.target,
      },
      actions: [],
    }
  }

  if (intent.kind === 'select-target') {
    const targetId = getActionTargetId(intent.target, world)
    return {
      uiState: {
        ...uiState,
        selectedTarget: intent.target,
        activeHud: hudForTarget(intent.target),
      },
      actions: [actionFactory.selectTarget(targetId)],
    }
  }

  if (intent.kind === 'clear-selection') {
    return {
      uiState: {
        ...uiState,
        selectedTarget: { kind: 'empty' },
        activeHud: null,
      },
      actions: [actionFactory.selectTarget(undefined)],
    }
  }

  if (intent.kind === 'open-context-hud') {
    return {
      uiState: {
        ...uiState,
        activeHud: hudForTarget(intent.target),
      },
      actions: [],
    }
  }

  if (intent.kind === 'set-configuration-mode') {
    return {
      uiState: {
        ...uiState,
        configurationMode: intent.mode,
        activeHud: null,
        selectedTarget: { kind: 'empty' },
        statusMessage: undefined,
      },
      actions: [actionFactory.selectTarget(undefined)],
    }
  }

  if (intent.kind === 'place-entity') {
    const anchorId = intent.anchorId ?? getSelectedAnchorId(uiState, world)
    const anchor = anchorId == null ? null : world.anchors[anchorId] ?? null
    const policy = anchor == null
      ? null
      : policySystem?.evaluate(world, { kind: 'anchor', anchorId: anchor.id }, uiState.configurationMode) ?? null
    const canPlace =
      anchor != null &&
      (
        policySystem?.canPlace(world, intent.entityTypeId, anchor.id, uiState.configurationMode) ??
        anchor.occupiedBy == null
      )
    return {
      uiState:
        anchor == null || !canPlace
          ? {
              ...uiState,
              statusMessage: policy?.message ?? 'Select a compatible empty anchor before placing this item.',
            }
          : {
              ...uiState,
              selectedTarget: { kind: 'empty' },
              activeHud: null,
              statusMessage: undefined,
            },
      actions:
        anchor == null || !canPlace
          ? []
          : [actionFactory.placeEntity(intent.entityTypeId, anchor.id)],
    }
  }

  if (intent.kind === 'replace-entity') {
    const policy = policySystem?.evaluate(
      world,
      { kind: 'entity', entityId: intent.entityId },
      uiState.configurationMode
    )
    const canReplace =
      policySystem?.canReplace(world, intent.entityId, intent.entityTypeId, uiState.configurationMode) ?? false
    const action = canReplace ? actionFactory.replaceEntity?.(intent.entityId, intent.entityTypeId) ?? null : null
    return {
      uiState:
        action == null
          ? {
              ...uiState,
              statusMessage: policy?.message ?? 'Replacement is not available in the current setup mode.',
            }
          : {
              ...uiState,
              selectedTarget: { kind: 'empty' },
              activeHud: null,
              statusMessage: undefined,
            },
      actions: action == null ? [] : [action],
    }
  }

  if (intent.kind === 'remove-entity') {
    if (policySystem != null && !policySystem.canRemove(world, intent.entityId, uiState.configurationMode)) {
      const policy = policySystem.evaluate(
        world,
        { kind: 'entity', entityId: intent.entityId },
        uiState.configurationMode
      )
      return {
        uiState: {
          ...uiState,
          statusMessage: policy.message,
        },
        actions: [],
      }
    }
    return {
      uiState: {
        ...uiState,
        selectedTarget: { kind: 'empty' },
        activeHud: null,
        statusMessage: undefined,
      },
      actions: [actionFactory.removeEntity(intent.entityId)],
    }
  }

  if (intent.kind === 'run-command') {
    const action = actionFactory.runCommand?.(intent.commandId, intent.sourceId) ?? null
    return {
      uiState,
      actions: action == null ? [] : [action],
    }
  }

  return { uiState, actions: [] }
}
