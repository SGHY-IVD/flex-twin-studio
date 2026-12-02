import { useCallback, useMemo, useState } from 'react'
import {
  FLEX_ACTIONS,
  FLEX_PLACEMENT_RULES,
  createDefaultFlexWorld,
  createFlexActionRunner,
  FLEX_RENDER_VIEWPORT,
  FlexStaticConfigurationValidator,
  flexRegistry,
} from '../devices/flex'
import { RuleEngine, createAction, type ConfigurationMode, type EntityTypeDefinition, type InspectableTargetInfo, type UserIntent, type WorldState } from '../kernel'
import { RenderCanvas } from './RenderCanvas'
import {
  createInitialUiState,
  dispatchUserIntent,
  getSelectedPanelTargetId,
  InteractionPolicySystem,
  resolveInspectableTarget,
  type UiState,
} from './interaction'
import { InspectorPanel } from './ui/InspectorPanel'
import { LibraryPanel } from './ui/LibraryPanel'
import { APP_COPY, type Locale } from './i18n'

export function App(): JSX.Element {
  const [world, setWorld] = useState<WorldState>(() => createDefaultFlexWorld())
  const [uiState, setUiState] = useState<UiState>(() => createInitialUiState())
  const [locale, setLocale] = useState<Locale>('zh')
  const copy = APP_COPY[locale]
  const ruleEngine = useMemo(() => new RuleEngine(FLEX_PLACEMENT_RULES), [])
  const validator = useMemo(() => new FlexStaticConfigurationValidator(), [])
  const actionRunner = useMemo(() => createFlexActionRunner(flexRegistry, ruleEngine), [ruleEngine])
  const policySystem = useMemo(() => new InteractionPolicySystem({ registry: flexRegistry, ruleEngine }), [ruleEngine])
  const selectedPanelTargetId = getSelectedPanelTargetId(uiState)
  const targetPolicy = useMemo(
    () => policySystem.evaluate(world, uiState.selectedTarget, uiState.configurationMode),
    [policySystem, uiState.configurationMode, uiState.selectedTarget, world]
  )

  const applyAction = useCallback((action: Parameters<typeof actionRunner.apply>[1]): void => {
    setWorld(current => {
      try {
        return actionRunner.apply(current, action).world
      } catch (error) {
        console.error(error)
        setUiState(currentUiState => ({
          ...currentUiState,
          statusMessage: error instanceof Error ? error.message : 'Action failed.',
        }))
        return current
      }
    })
  }, [actionRunner])

  const actionFactory = useMemo(() => ({
    selectTarget: (targetId?: string) => createAction(FLEX_ACTIONS.selectTarget, { targetId }),
    placeEntity: (entityTypeId: string, anchorId: string) =>
      createAction(FLEX_ACTIONS.placeEntity, { entityTypeId, anchorId }),
    replaceEntity: (entityId: string, entityTypeId: string) =>
      createAction(FLEX_ACTIONS.replaceEntity, { entityId, entityTypeId }),
    removeEntity: (entityId: string) => createAction(FLEX_ACTIONS.removeEntity, { entityId }),
  }), [])

  const dispatchIntent = useCallback((intent: UserIntent): void => {
    const result = dispatchUserIntent(uiState, world, intent, actionFactory, policySystem)
    setUiState({
      ...result.uiState,
      statusMessage: result.actions.length > 0 ? undefined : result.uiState.statusMessage,
    })
    result.actions.forEach(applyAction)
  }, [actionFactory, applyAction, policySystem, uiState, world])

  const handleSelectionChange = useCallback((info: InspectableTargetInfo | null): void => {
    dispatchIntent({
      kind: 'select-target',
      target: resolveInspectableTarget(world, info),
    })
  }, [dispatchIntent, world])

  const shouldShowAnchorProxy = useCallback((anchorId: string, currentWorld: WorldState): boolean => {
    return policySystem.shouldShowAnchorProxy(currentWorld, anchorId, uiState.configurationMode)
  }, [policySystem, uiState.configurationMode])

  const shouldShowEntity = useCallback((entityId: string, currentWorld: WorldState): boolean => {
    return policySystem.shouldShowEntity(currentWorld, entityId, uiState.configurationMode)
  }, [policySystem, uiState.configurationMode])

  const getAnchorProxyMaterial = useCallback((anchorId: string, currentWorld: WorldState) => {
    return policySystem.getAnchorProxyMaterial(currentWorld, anchorId, uiState.configurationMode)
  }, [policySystem, uiState.configurationMode])

  const placeEntity = (definition: EntityTypeDefinition, anchorId?: string): void => {
    dispatchIntent({
      kind: 'place-entity',
      entityTypeId: definition.id,
      anchorId: anchorId ?? targetPolicy.placementAnchor?.id,
    })
  }

  const removeEntity = (entityId: string): void => {
    dispatchIntent({ kind: 'remove-entity', entityId })
  }

  const replaceEntity = (entityId: string, definition: EntityTypeDefinition): void => {
    dispatchIntent({
      kind: 'replace-entity',
      entityId,
      entityTypeId: definition.id,
    })
  }

  const setConfigurationMode = (mode: ConfigurationMode): void => {
    dispatchIntent({ kind: 'set-configuration-mode', mode })
  }

  const configuredCount = Object.values(world.entities).filter(entity => !entity.locked).length
  const validationIssues = useMemo(() => validator.validate(world), [validator, world])

  return (
    <main className="app-shell">
      <RenderCanvas
        unavailableMessage={copy.viewportUnavailable}
        registry={flexRegistry}
        viewportCenter={FLEX_RENDER_VIEWPORT.center}
        world={world}
        shouldShowEntity={shouldShowEntity}
        shouldShowAnchorProxy={shouldShowAnchorProxy}
        getAnchorProxyMaterial={getAnchorProxyMaterial}
        onInspectableSelect={handleSelectionChange}
      />
      <header className="top-hud">
        <div className="brand-block">
          <span>FLEX Twin Studio</span>
          <strong>{copy.appSubtitle}</strong>
        </div>
        <div className="hud-facts">
          {import.meta.env.VITE_FLEX_LAB_PATH && (
            <a className="mode-button lab-link" href={import.meta.env.VITE_FLEX_LAB_PATH}>
              {copy.immersiveLab} <span aria-hidden="true">↗</span>
            </a>
          )}
          <div className="segmented-control" role="group" aria-label="Language">
            <button
              className={locale === 'zh' ? 'mode-button active' : 'mode-button'}
              onClick={() => setLocale('zh')}
              type="button"
            >
              中文
            </button>
            <button
              className={locale === 'en' ? 'mode-button active' : 'mode-button'}
              onClick={() => setLocale('en')}
              type="button"
            >
              EN
            </button>
          </div>
          <button
            className={uiState.configurationMode === 'inspect' ? 'mode-button active' : 'mode-button'}
            onClick={() => setConfigurationMode('inspect')}
            type="button"
          >
            {copy.modes.inspect}
          </button>
          <button
            className={uiState.configurationMode === 'consumable-setup' ? 'mode-button active' : 'mode-button'}
            onClick={() => setConfigurationMode('consumable-setup')}
            type="button"
          >
            {copy.modes['consumable-setup']}
          </button>
          <button
            className={uiState.configurationMode === 'hardware-setup' ? 'mode-button active' : 'mode-button'}
            onClick={() => setConfigurationMode('hardware-setup')}
            type="button"
          >
            {copy.modes['hardware-setup']}
          </button>
          <span>{configuredCount} {copy.stats.entities}</span>
          <span>{validationIssues.length} {copy.stats.issues}</span>
          <span>{copy.stats.status}: {world.mode}</span>
        </div>
      </header>
      <aside className="right-hud">
        <InspectorPanel
          copy={copy}
          policy={targetPolicy}
          targetId={selectedPanelTargetId}
          world={world}
          onRemove={removeEntity}
        />
        <LibraryPanel
          activeAnchorLabel={targetPolicy.placementAnchor?.label ?? null}
          lockedMessage={
            uiState.selectedTarget.kind !== 'empty' &&
            (targetPolicy.locked ||
              (targetPolicy.placeableItems.length === 0 && targetPolicy.replaceableItems.length === 0))
              ? targetPolicy.message
              : null
          }
          placeableItems={targetPolicy.placeableItems}
          replaceableItems={targetPolicy.replaceableItems}
          copy={copy}
          onSelect={placeEntity}
          onReplace={replaceEntity}
        />
      </aside>
      <footer className="bottom-hint">
        {uiState.statusMessage ?? copy.hints.default}
      </footer>
    </main>
  )
}

