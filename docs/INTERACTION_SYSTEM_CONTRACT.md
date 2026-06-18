# Interaction System Contract

The interaction system translates low-level renderer input into device-level user intent.

It is separate from UI rendering and separate from device state mutation.

## Event Flow

```text
Pointer / raycast / hitbox
  -> InspectableInfo, optionally with surface metadata
  -> InteractionTarget
  -> UserIntent
  -> IntentDispatcher
  -> UI state and/or business Action
  -> ActionRunner
  -> WorldState
```

Renderers may detect what was hit. They do not decide what that hit means.

UI components may display available actions. They do not directly mutate `WorldState`.

## Targets

Reserved target kinds:

- `entity`: a mounted or free-standing entity
- `anchor`: a slot, mount, stack-top, screen surface, or other attachment point
- `well`: a labware well such as `A1`
- `screen-region`: a virtual region on a device screen
- `command`: a UI or device command target
- `empty`: no interactive target

Only `entity` and `anchor` are actively used in v0. The other target types are reserved for well HUDs, virtual screens, and action controls.

## Surface Metadata

Renderer hits may include surface metadata:

```ts
{
  id: 'flex',
  sourceEntityId: 'flex',
  surface: {
    meshName: 'FLEX_BODY_MESH',
    materialName: 'MAT_INTERACTIVE_SCREEN',
    regionRole: 'screen',
    regionId: 'screen',
    worldPoint: { x, y, z },
  },
}
```

Surface metadata is useful when the real-world affordance is a material region rather than a whole mesh.

Examples:

- `MAT_INTERACTIVE_SCREEN` maps to a `screen-region` target
- `MAT_INTERACTIVE_BUTTON` can map to a future command target
- `MAT_STATE_LED` can map to a status HUD target
- `MAT_INTERACTIVE_GRIP_PAD` can map to gripper jaw inspection
- well materials can map to future `well` targets

Renderer runtimes may infer a coarse `regionRole` from material names, but this is only a semantic hint. Business policy still decides whether an action is allowed.

Material names should identify surface roles, not state-dependent legality. For example, `MAT_INTERACTIVE_SCREEN` is valid; `MAT_CAN_OPEN_PROTOCOL_WHEN_IDLE` is not.

## Intents

Reserved intent kinds:

- `hover-target`
- `select-target`
- `clear-selection`
- `open-context-hud`
- `set-configuration-mode`
- `place-entity`
- `replace-entity`
- `remove-entity`
- `run-command`

An intent may update UI state, emit business actions, or both.

## Configuration Modes

The app-level configuration mode is interaction policy, not physical legality.

- `inspect`: read-only inspection. Selection and HUDs are allowed. Placement and removal are blocked.
- `consumable-setup`: labware stack setup mode. Allows `adapter`, `labware`, `tiprack`, and future `lid` operations.
- `hardware-setup`: maintenance setup mode. Allows `module`, `tool`, and `gripper` operations.
- `run-locked`: active run lock. Selection remains available, but all structural mutation is blocked.

The current mode is stored in `UiState.configurationMode`.

Changing mode clears the active HUD and selected target. This avoids stale library buttons applying to a target that is no longer legal in the new mode.

## Interaction Policy

`InteractionPolicySystem` converts the current target, world, registry, rule engine, and configuration mode into a pure policy DTO.

It answers:

- which anchor is selected
- which entity or occupied entity is being inspected
- which anchor should receive placement, including stack-top traversal
- which anchor proxies should be visible in the current configuration mode
- which entities should be visible in the current configuration mode
- which entity types are placeable in the current mode
- which entity types can replace the selected attached entity
- whether the selected entity can be removed
- which stack layers should be shown in the HUD
- why the target is locked or read-only

The UI consumes policy results. It must not rebuild placement or removal legality on its own.

Policy does not mutate `WorldState`. Mutation still goes through `IntentDispatcher -> ActionRunner`.

## Rule Boundary

`RuleEngine` owns hard physical and business legality:

- anchor existence
- anchor occupancy
- anchor accepted entity kind
- module/tool/gripper placement rules
- deck or stack compatibility

`InteractionPolicySystem` owns current interaction availability:

- inspect-only behavior
- labware stack setup vs hardware setup
- run lock behavior
- mode-specific anchor proxy visibility
- visible library filtering
- remove/replace availability by mode
- stack traversal from a selected slot or entity to the current top anchor

This split keeps protocol actions, future static setup actions, and UI interaction modes from duplicating physical placement rules.

## Replace Semantics

Replacement is an atomic setup operation.

The first supported operation is entity replacement at the existing anchor:

```text
selected entity
  -> original entity.anchorId
  -> remove selected entity tree
  -> place replacement entity at the same anchor
  -> select replacement entity
```

Current replacement intentionally removes descendants with the replaced entity. This keeps world state simple and avoids reparenting child labware across incompatible parents. Future compatibility rules may add explicit child-preserving replacement modes.

Replacing a lower layer clears upper layers:

- replacing a module removes its adapter/labware/tiprack children
- replacing an adapter removes its labware/tiprack children
- replacing labware or a tip rack removes future lids or entity-local children

This is physical setup behavior, not a UI shortcut. UI should warn when useful, but the action semantics are defined in the business layer.

Policy exposes replacement candidates through `TargetPolicy.replaceableItems`. UI components display that list; they do not infer replacement compatibility.

## Anchor Proxy Visibility

Renderer projection may receive a generic anchor filter. The filter is produced by interaction policy.

- `inspect`: no anchor placement proxies are projected.
- `run-locked`: no anchor placement proxies are projected.
- `consumable-setup`: deck slots and compatible empty stack-top anchors may be projected; hardware mounts are hidden.
- `hardware-setup`: deck slots and hardware mounts may be projected; labware stack anchors are hidden.

Visible `stack-top` proxies are selectable. This lets users configure module and adapter tops directly without forcing every interaction through the underlying deck slot.

## Entity Visibility

Entity visibility is also policy-driven.

- `inspect`: all entities are visible, but no placement proxies are projected.
- `consumable-setup`: all entities are visible; editable anchors belong to the labware stack layer.
- `hardware-setup`: labware stack entities (`adapter`, `labware`, `tiprack`, `lid`) are hidden in the render projection; the `WorldState` is not mutated.
- `run-locked`: all entities are visible, but no placement proxies are projected.

Render filtering must not delete business state. Hidden labware stack entities remain attached and are available when returning to inspect or consumable setup mode.

Hardware setup treats each deck slot as a hardware layer access point. If a slot contains a direct labware stack entity, the hardware replacement action removes that whole stack before placing a module. If a slot contains a module, replacing the module removes the adapter/labware/tiprack stack above it.

If a parent entity is hidden, its render descendants are also omitted from the snapshot. Children must not be reparented to the render root.

## UI Feedback

Blocked actions must provide feedback through UI state instead of silently doing nothing.

Current feedback rules:

- successful place/replace clears the active HUD and stale selection
- blocked place/replace/remove sets `UiState.statusMessage`
- mode changes clear selection and emit a selection reset action
- library rows carry their intended anchor/entity target; the app does not reinterpret stale buttons against the current selection

## Current Implementation

Runtime files:

- `src/app/interaction/InteractionSystem.ts`
- `src/app/interaction/IntentDispatcher.ts`
- `src/app/interaction/InteractionPolicySystem.ts`
- `src/kernel/contracts/interaction.ts`

`RenderCanvas` forwards renderer inspectable hits as input. `App` wires systems together but should not interpret target semantics itself.

## Testing Rule

Interaction semantics must be testable without Three.js.

Current pure tests:

- `tests/interaction.test.ts`
- `tests/interactionPolicy.test.ts`

Examples:

- inspectable `slot:D1` resolves to an anchor target
- selecting an anchor emits a select action and enables placement
- selecting an entity opens entity inspection without enabling placement
- placing without a selected anchor emits no action
- removing an entity clears UI selection and emits a remove action
- labware stack mode can place labware/tipracks/adapters/lids but not modules
- hardware mode can place modules and tools but not labware stack entities
- occupied slots resolve to stack-top anchors when the selected entity is stackable
- inspect and run-locked modes block placement and removal
- removal follows configuration domains

## Boundaries

Allowed in renderer runtime:

- pointer events
- camera controls
- raycast
- hitbox detection
- hover/selection highlight presentation

Not allowed in renderer runtime:

- placement legality
- direct `WorldState` mutation
- direct deck/labware/module rules
- protocol action interpretation

Allowed in UI:

- display selected target details
- display placement libraries
- emit user intents
- display HUDs and command buttons

Not allowed in UI:

- manual entity attachment
- manual anchor occupancy edits
- direct renderer object parenting

Business changes must enter through actions.
