import assert from 'node:assert/strict'
import {
  FLEX_ACTIONS,
  FLEX_PLACEMENT_RULES,
  createDefaultFlexWorld,
  createFlexActionRunner,
  flexRegistry,
} from '../src/devices/flex'
import { RuleEngine, type Action, type WorldState } from '../src/kernel'
import {
  createInitialUiState,
  dispatchUserIntent,
  getSelectedAnchorId,
  getSelectedPanelTargetId,
  InteractionPolicySystem,
  resolveInspectableTarget,
  type IntentActionFactory,
  type UiState,
} from '../src/app/interaction'

const actionFactory: IntentActionFactory = {
  selectTarget: (targetId?: string) => makeAction('select', { targetId }),
  placeEntity: (entityTypeId: string, anchorId: string) => makeAction('place', { entityTypeId, anchorId }),
  replaceEntity: (entityId: string, entityTypeId: string) => makeAction('replace', { entityId, entityTypeId }),
  removeEntity: (entityId: string) => makeAction('remove', { entityId }),
}

test('inspectable ids resolve to interaction targets without renderer dependencies', () => {
  const world = createDefaultFlexWorld()

  assert.deepEqual(resolveInspectableTarget(world, { id: 'aa:D1' }), {
    kind: 'anchor',
    anchorId: 'aa:D1',
  })
  assert.deepEqual(resolveInspectableTarget(world, { id: 'cutout:D1' }), {
    kind: 'anchor',
    anchorId: 'cutout:D1',
  })
  assert.deepEqual(resolveInspectableTarget(world, { id: 'pipette-left' }), {
    kind: 'entity',
    entityId: 'pipette-left',
  })
  assert.deepEqual(resolveInspectableTarget(world, { id: 'unknown' }), { kind: 'empty' })
  assert.deepEqual(resolveInspectableTarget(world, null), { kind: 'empty' })
})

test('inspectable material surface metadata resolves semantic interaction regions', () => {
  const world = createDefaultFlexWorld()

  assert.deepEqual(resolveInspectableTarget(world, {
    id: 'flex',
    sourceEntityId: 'flex',
    surface: {
      meshName: 'FLEX_BODY_MESH',
      materialName: 'MAT_INTERACTIVE_SCREEN',
      regionRole: 'screen',
      regionId: 'screen',
    },
  }), {
    kind: 'screen-region',
    screenId: 'flex',
    regionId: 'screen',
  })

  assert.deepEqual(resolveInspectableTarget(world, {
    id: 'pipette-left',
    sourceEntityId: 'pipette-left',
    surface: {
      meshName: 'PIPETTE_SINGLE_CHANNEL_MESH',
      materialName: 'MAT_BODY_WHITE',
      regionRole: 'visual',
      regionId: 'body_white',
    },
  }), {
    kind: 'entity',
    entityId: 'pipette-left',
  })
})

test('selecting an anchor updates UI state and emits a select action', () => {
  const world = createDefaultFlexWorld()
  const result = dispatchUserIntent(
    createInitialUiState(),
    world,
    { kind: 'select-target', target: { kind: 'anchor', anchorId: 'aa:D1' } },
    actionFactory
  )

  assert.deepEqual(result.uiState.selectedTarget, { kind: 'anchor', anchorId: 'aa:D1' })
  assert.deepEqual(result.uiState.activeHud, { kind: 'anchor', anchorId: 'aa:D1' })
  assert.equal(getSelectedAnchorId(result.uiState, world), 'aa:D1')
  assert.equal(getSelectedPanelTargetId(result.uiState), 'aa:D1')
  assert.deepEqual(result.actions.map(action => action.type), ['select'])
  assert.deepEqual(result.actions[0].payload, { targetId: 'aa:D1' })
})

test('selecting an entity updates UI state and does not expose a placement anchor', () => {
  const world = createDefaultFlexWorld()
  const result = dispatchUserIntent(
    createInitialUiState(),
    world,
    { kind: 'select-target', target: { kind: 'entity', entityId: 'pipette-left' } },
    actionFactory
  )

  assert.deepEqual(result.uiState.selectedTarget, { kind: 'entity', entityId: 'pipette-left' })
  assert.deepEqual(result.uiState.activeHud, { kind: 'entity', entityId: 'pipette-left' })
  assert.equal(getSelectedAnchorId(result.uiState, world), null)
  assert.equal(getSelectedPanelTargetId(result.uiState), 'pipette-left')
  assert.deepEqual(result.actions[0].payload, { targetId: 'pipette-left' })
})

test('placing an entity uses the selected addressable area when no explicit anchor is provided', () => {
  const world = createDefaultFlexWorld()
  const selected = dispatchUserIntent(
    createInitialUiState(),
    world,
    { kind: 'select-target', target: { kind: 'anchor', anchorId: 'aa:D1' } },
    actionFactory
  ).uiState
  const result = dispatchUserIntent(
    selected,
    world,
    { kind: 'place-entity', entityTypeId: 'labware.nest.96-wellplate' },
    actionFactory
  )

  assert.deepEqual(result.actions.map(action => action.type), ['place'])
  assert.deepEqual(result.actions[0].payload, {
    entityTypeId: 'labware.nest.96-wellplate',
    anchorId: 'aa:D1',
  })
})

test('successful placement clears the active HUD to prevent stale library actions', () => {
  const world = createDefaultFlexWorld()
  const selected = dispatchUserIntent(
    createInitialUiState(),
    world,
    { kind: 'select-target', target: { kind: 'anchor', anchorId: 'aa:D1' } },
    actionFactory
  ).uiState
  const result = dispatchUserIntent(
    selected,
    world,
    { kind: 'place-entity', entityTypeId: 'labware.nest.96-wellplate', anchorId: 'aa:D1' },
    actionFactory
  )

  assert.deepEqual(result.uiState.selectedTarget, { kind: 'empty' })
  assert.equal(result.uiState.activeHud, null)
  assert.equal(result.uiState.statusMessage, undefined)
  assert.deepEqual(result.actions.map(action => action.type), ['place'])
})

test('blocked placement reports policy feedback', () => {
  const ruleEngine = new RuleEngine(FLEX_PLACEMENT_RULES)
  const policySystem = new InteractionPolicySystem({ registry: flexRegistry, ruleEngine })
  const selected = {
    ...createInitialUiState(),
    configurationMode: 'hardware-setup' as const,
    selectedTarget: { kind: 'anchor' as const, anchorId: 'aa:D1' },
    activeHud: { kind: 'anchor' as const, anchorId: 'aa:D1' },
  }
  const result = dispatchUserIntent(
    selected,
    createDefaultFlexWorld(),
    {
      kind: 'place-entity',
      entityTypeId: 'labware.nest.96-wellplate',
      anchorId: 'aa:D1',
    },
    actionFactory,
    policySystem
  )

  assert.deepEqual(result.actions, [])
  const message = result.uiState.statusMessage
  if (message == null) throw new Error('Expected blocked placement feedback.')
  assert.equal(message.length > 0, true)
})

test('placing an entity without a selected anchor emits no action', () => {
  const result = dispatchUserIntent(
    createInitialUiState(),
    createDefaultFlexWorld(),
    { kind: 'place-entity', entityTypeId: 'labware.nest.96-wellplate' },
    actionFactory
  )

  assert.deepEqual(result.actions, [])
})

test('placing an entity on an occupied selected anchor emits no action', () => {
  const actionRunner = createFlexActionRunner(flexRegistry, new RuleEngine(FLEX_PLACEMENT_RULES))
  const placed = actionRunner.apply(
    createDefaultFlexWorld(),
    makeAction(FLEX_ACTIONS.placeEntity, {
      entityTypeId: 'labware.nest.96-wellplate',
      anchorId: 'aa:D1',
    })
  ).world
  const selected = {
    ...createInitialUiState(),
    selectedTarget: { kind: 'anchor' as const, anchorId: 'aa:D1' },
    activeHud: { kind: 'anchor' as const, anchorId: 'aa:D1' },
  }

  const result = dispatchUserIntent(
    selected,
    placed,
    { kind: 'place-entity', entityTypeId: 'labware.nest.12-reservoir' },
    actionFactory
  )

  assert.deepEqual(result.actions, [])
})

test('placing an entity on an explicit occupied anchor emits no action', () => {
  const actionRunner = createFlexActionRunner(flexRegistry, new RuleEngine(FLEX_PLACEMENT_RULES))
  const placed = actionRunner.apply(
    createDefaultFlexWorld(),
    makeAction(FLEX_ACTIONS.placeEntity, {
      entityTypeId: 'labware.nest.96-wellplate',
      anchorId: 'aa:D1',
    })
  ).world

  const result = dispatchUserIntent(
    createInitialUiState(),
    placed,
    {
      kind: 'place-entity',
      entityTypeId: 'labware.nest.12-reservoir',
      anchorId: 'aa:D1',
    },
    actionFactory
  )

  assert.deepEqual(result.actions, [])
})

test('removing an entity clears selection and emits a remove action', () => {
  const selected = {
    ...createInitialUiState(),
    selectedTarget: { kind: 'entity' as const, entityId: 'pipette-left' },
    activeHud: { kind: 'entity' as const, entityId: 'pipette-left' },
  }
  const result = dispatchUserIntent(
    selected,
    createDefaultFlexWorld(),
    { kind: 'remove-entity', entityId: 'pipette-left' },
    actionFactory
  )

  assert.deepEqual(result.uiState.selectedTarget, { kind: 'empty' })
  assert.equal(result.uiState.activeHud, null)
  assert.deepEqual(result.actions.map(action => action.type), ['remove'])
  assert.deepEqual(result.actions[0].payload, { entityId: 'pipette-left' })
})

test('replace intent is gated by interaction policy', () => {
  const ruleEngine = new RuleEngine(FLEX_PLACEMENT_RULES)
  const actionRunner = createFlexActionRunner(flexRegistry, ruleEngine)
  const policySystem = new InteractionPolicySystem({ registry: flexRegistry, ruleEngine })
  const placed = actionRunner.apply(
    createDefaultFlexWorld(),
    makeAction(FLEX_ACTIONS.placeEntity, {
      entityTypeId: 'labware.nest.96-wellplate',
      anchorId: 'aa:D1',
    })
  ).world
  const labwareId = placed.anchors['aa:D1'].occupiedBy
  assert.ok(labwareId)

  const allowed = dispatchUserIntent(
    createInitialUiState(),
    placed,
    {
      kind: 'replace-entity',
      entityId: labwareId,
      entityTypeId: 'labware.nest.12-reservoir',
    },
    actionFactory,
    policySystem
  )
  assert.deepEqual(allowed.actions.map(action => action.type), ['replace'])
  assert.deepEqual(allowed.uiState.selectedTarget, { kind: 'empty' })
  assert.equal(allowed.uiState.activeHud, null)

  const hardwareUiState = {
    ...createInitialUiState(),
    configurationMode: 'hardware-setup' as const,
  }
  const blocked = dispatchUserIntent(
    hardwareUiState,
    placed,
    {
      kind: 'replace-entity',
      entityId: labwareId,
      entityTypeId: 'labware.nest.12-reservoir',
    },
    actionFactory,
    policySystem
  )
  assert.deepEqual(blocked.actions, [])
  assert.equal(typeof blocked.uiState.statusMessage, 'string')
})

test('mode switching clears stale selections and emits selection reset', () => {
  const uiState = {
    ...createInitialUiState(),
    selectedTarget: { kind: 'anchor' as const, anchorId: 'aa:D1' },
    activeHud: { kind: 'anchor' as const, anchorId: 'aa:D1' },
    statusMessage: 'stale',
  }
  const result = dispatchUserIntent(
    uiState,
    createDefaultFlexWorld(),
    { kind: 'set-configuration-mode', mode: 'hardware-setup' },
    actionFactory
  )

  assert.equal(result.uiState.configurationMode, 'hardware-setup')
  assert.deepEqual(result.uiState.selectedTarget, { kind: 'empty' })
  assert.equal(result.uiState.activeHud, null)
  assert.equal(result.uiState.statusMessage, undefined)
  assert.deepEqual(result.actions.map(action => action.type), ['select'])
  assert.deepEqual(result.actions[0].payload, { targetId: undefined })
})

test('interaction intents can drive the real Flex static placement flow', () => {
  const actionRunner = createFlexActionRunner(flexRegistry, new RuleEngine(FLEX_PLACEMENT_RULES))
  let world = createDefaultFlexWorld()
  let uiState: UiState = createInitialUiState()

  let result = dispatchUserIntent(
    uiState,
    world,
    { kind: 'select-target', target: { kind: 'anchor', anchorId: 'aa:D1' } },
    realActionFactory()
  )
  uiState = result.uiState
  result.actions.forEach(action => {
    world = actionRunner.apply(world, action).world
  })
  assert.equal(world.selection?.selectedEntityId, undefined)
  assert.equal(getSelectedAnchorId(uiState, world), 'aa:D1')

  result = dispatchUserIntent(
    uiState,
    world,
    { kind: 'place-entity', entityTypeId: 'labware.nest.96-wellplate' },
    realActionFactory()
  )
  uiState = result.uiState
  result.actions.forEach(action => {
    world = actionRunner.apply(world, action).world
  })
  const placedId = world.anchors['aa:D1'].occupiedBy
  assert.ok(placedId)
  assert.equal(world.entities[placedId].typeId, 'labware.nest.96-wellplate')
  assert.equal(world.selection?.selectedEntityId, placedId)

  result = dispatchUserIntent(
    uiState,
    world,
    { kind: 'place-entity', entityTypeId: 'labware.nest.12-reservoir', anchorId: 'aa:D1' },
    realActionFactory()
  )
  assert.deepEqual(result.actions, [])

  result = dispatchUserIntent(
    uiState,
    world,
    { kind: 'remove-entity', entityId: placedId },
    realActionFactory()
  )
  uiState = result.uiState
  result.actions.forEach(action => {
    world = actionRunner.apply(world, action).world
  })
  assert.equal(world.anchors['aa:D1'].occupiedBy, undefined)
  assert.deepEqual(uiState.selectedTarget, { kind: 'empty' })
})

function realActionFactory(): IntentActionFactory {
  return {
    selectTarget: targetId => makeAction(FLEX_ACTIONS.selectTarget, { targetId }),
    placeEntity: (entityTypeId, anchorId) => makeAction(FLEX_ACTIONS.placeEntity, { entityTypeId, anchorId }),
    replaceEntity: (entityId, entityTypeId) => makeAction(FLEX_ACTIONS.replaceEntity, { entityId, entityTypeId }),
    removeEntity: entityId => makeAction(FLEX_ACTIONS.removeEntity, { entityId }),
  }
}

function makeAction(type: string, payload: unknown): Action {
  return {
    id: `${type}:test`,
    type,
    payload,
    source: { kind: 'user' },
    createdAt: 0,
  }
}

function test(name: string, run: () => void): void {
  try {
    run()
    console.log(`PASS ${name}`)
  } catch (error) {
    console.error(`FAIL ${name}`)
    console.error(error instanceof Error ? error.stack : error)
    process.exitCode = 1
  }
}
