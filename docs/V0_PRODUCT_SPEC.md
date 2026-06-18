# V0 Product Spec

## Goal

Create a clean local baseline for a FLEX static configuration simulator.

The first version proves the architecture, not protocol playback or animation.

## User Experience

The app opens directly into a full-screen 3D workbench:

- Flex device is visible immediately.
- Users rotate, pan, and zoom the scene.
- Users select deck slots or hardware mounts.
- A compact library appears for compatible items in the current configuration mode.
- Users can switch between inspect, labware stack setup, and hardware setup.
- Hardware setup visually hides labware stack entities so module and tool configuration is not mixed with adapter/labware setup.
- Selecting an item places it through an action.
- Inspector shows the selected entity or anchor.
- Removing an entity also goes through an action and follows the active configuration mode.
- Replacing an attached entity is atomic and keeps the replacement on the same anchor.
- Replacing a lower stack layer removes its upper layers.
- Replacing hardware on a deck slot clears the labware stack on that slot.
- The library supports lightweight search across labels, categories, ids, and tags.
- Blocked actions show a status message instead of failing silently.

## In Scope

- static device view
- deck slot configuration
- hardware mount configuration
- interaction policy modes
- module -> adapter -> labware/tiprack stack traversal
- module/adapter/labware stack replacement with physical descendant clearing
- entity replacement from the selected entity HUD
- basic configuration integrity issue count
- parent/anchor/back-reference/stack-order validation
- basic placement rules
- explicit asset-error markers for missing registered artwork; expected placeholders should come from generated GLB assets
- GLB display for Flex body, pipettes, and gripper
- Web build
- Electron packaged directory build

## Out Of Scope

- official protocol analysis
- protocol timeline UI
- physical motion playback
- GLB animation clips
- liquid state
- persistence to disk
- cloud sync or GitHub publication
- room/avatar scene runtime, although its authoring contract is reserved in `docs/SCENE_AUTHORING_PIPELINE.md`

## Acceptance Criteria

- Every persistent state change enters through `ActionRunner`.
- UI does not directly mutate `WorldState`.
- User input is interpreted through the interaction/intent layer.
- Renderer consumes `RenderSnapshot`, not world internals.
- Hardware mode hides labware stack entities through render projection only; it does not delete them from `WorldState`.
- After place/replace, stale HUD library actions are closed.
- Replacing modules or adapters removes upper stack children.
- `pnpm.CMD run test` passes.
- `pnpm.CMD run build` passes.
- `pnpm.CMD run pack` creates a Windows app directory.
