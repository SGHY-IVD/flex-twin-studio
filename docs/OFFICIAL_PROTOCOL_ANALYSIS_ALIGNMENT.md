# Official Protocol Analysis Alignment

This document records how FLEX Twin Studio should align with the local Opentrons source tree for protocol loading, shared-data facts, and future action sequence execution.

Local Opentrons source inspected:

- `C:\Users\wc38h\Documents\New project\opentrons-source`
- local HEAD at time of review: `9acd3f5`

The goal is not to reimplement Opentrons protocol analysis. Static physical truth comes from Opentrons shared-data. Dynamic protocol truth comes from the official Opentrons analyzer. FLEX Twin Studio adapts those official facts into this project's device-world state, semantic action model, and presentation layer.

Official Opentrons payloads keep official schemas. Project schemas may define adapter outputs or project-owned boundaries, but they must not duplicate official source data schemas.

## Official Sources Of Truth

Static physical facts come from Opentrons shared-data:

- `shared-data/deck/definitions/5/ot3_standard.json`
- `shared-data/robot/definitions/1/ot3.json`
- `shared-data/labware/definitions/2/**`
- `shared-data/js/types.ts`
- `shared-data/js/helpers/deckConfiguration/getAddressableAreaFrom.ts`
- `shared-data/js/helpers/deckConfiguration/getFixtureFrom.ts`
- `shared-data/js/helpers/deckConfiguration/getVisualSlotFrom.ts`
- `shared-data/js/helpers/getStackedItemsOnStartingDeck.ts`
- `shared-data/js/helpers/parseProtocolCommands.ts`
- `shared-data/js/helpers/parseProtocolData.ts`

Protocol analysis and app consumption come from:

- `api-client/src/protocols/createProtocolAnalysis.ts`
- `api-client/src/protocols/getProtocolAnalysisAsDocument.ts`
- `react-api-client/src/protocols/useCreateProtocolAnalysisMutation.ts`
- `app/src/transformations/analysis/parseProtocolAnalysisOutput.ts`
- `shared-data/protocol/types/schemaV8/index.ts`
- `shared-data/command/types/index.ts`
- `shared-data/command/types/setup.ts`
- `shared-data/command/types/gantry.ts`
- `shared-data/command/types/pipetting.ts`

The project boundary is:

```text
shared-data -> static entities, anchors, asset templates, compatibility rules
official analyzer -> structured command sequence, setup resources, analysis errors
FDT adapters -> semantic actions, world state, motion targets, presentation
```

Do not build a local Python protocol parser. Do not infer official API behavior by reading scripts directly. Protocol scripts must go through official analysis first.

Official 2D visualization and timeline state reduction come from:

- `protocol-visualization/src/organisms/VisualizerContainer/index.tsx`
- `protocol-visualization/src/organisms/AnnotatedSteps/utils.ts`
- `protocol-visualization/src/organisms/StepDetailContainer/index.tsx`
- `step-generation/src/utils/constructInvariantContextFromAnalysis.ts`
- `step-generation/src/utils/createTimelineFromRunCommands.ts`
- `components/src/organisms/CommandText/**`

Official command text and i18n come from:

- `components/src/organisms/CommandText/getCommandData.ts`
- `components/src/organisms/CommandText/useCommandTextString/**`
- `app/src/assets/localization/en/command_type_summary.json`
- `app/src/assets/localization/zh/command_type_summary.json`

## Official Protocol Loading Flow

The official App does not parse a Python protocol into robot actions in the React frontend.

The flow is:

1. The app uploads or references a protocol resource.
2. The app calls `POST /protocols/{protocolKey}/analyses` through `createProtocolAnalysis`.
3. Robot/server analysis runs the protocol engine and returns one or more `ProtocolAnalysisSummary` records.
4. The app fetches the completed analysis document through `GET /protocols/{protocolId}/analyses/{analysisId}/asDocument`.
5. The returned `CompletedProtocolAnalysis` or `ProtocolAnalysisOutput` contains semantic runtime commands, loaded pipettes, modules, labware, liquids, errors, runtime parameters, and optional labware offsets.

The frontend source of protocol truth is therefore the analysis document, especially:

- `commands: RunTimeCommand[]`
- `pipettes: LoadedPipette[]`
- `modules: LoadedModule[]`
- `labware: LoadedLabware[]`
- `liquids: Liquid[]`
- `errors: AnalysisError[]`
- `labwareOffsets?: LabwareOffsetRecord[]`

`parseProtocolAnalysisOutput` fills stale or missing top-level `pipettes`, `modules`, and `labware` by parsing load commands. This is a compatibility repair, not a second protocol parser.

## What A RunTimeCommand Is

`RunTimeCommand` is a semantic command. It is not a physical motor trajectory.

Official command families include:

- setup commands: `loadPipette`, `loadModule`, `loadLabware`, `loadLid`, `loadLidStack`, `moveLabware`, `loadLiquid`, `configureNozzleLayout`, `setTipState`
- gantry commands: `home`, `moveToWell`, `moveToSlot`, `moveToCoordinates`, `moveRelative`, `moveToAddressableArea`, `retractAxis`
- pipetting commands: `pickUpTip`, `dropTip`, `aspirate`, `dispense`, `blowout`, `touchTip`, `airGapInPlace`, `prepareToAspirate`, `liquidProbe`
- module commands: thermocycler, heater-shaker, temperature, magnetic, absorbance reader, vacuum module, Flex Stacker commands
- timing and incidental commands: delay/wait, rail lights, status bar
- robot/device commands: gripper jaw commands, camera/image commands, unsafe commands

Each command has identity/status metadata plus typed `params` and optional `result`.

Important rule: command `result` values often carry IDs, definitions, offsets, location sequences, measured positions, or state needed to build the visual world. Our adapter must preserve these external IDs.

Important motion rule: the project should prefer command semantics over raw coordinates.

For commands that name a pipette, labware, well, module, slot, addressable area, or location sequence, compile those semantic references into project actions that target anchors. Resolve coordinates locally from the current `WorldState`, official shared-data, generated anchor catalogs, labware offsets, tool geometry, and optional command offsets.

Official command coordinates are retained for three cases:

- the command itself is coordinate-based, such as `moveToCoordinates` or `moveRelative`
- semantic location data is unavailable and coordinates are the only usable fallback
- validation/debugging compares official output against project-resolved device-mm targets

Do not wire official analysis coordinates directly to renderer object transforms. That bypasses the business world, breaks renderer replaceability, and makes mesh/asset changes affect protocol behavior.

## Official 2D Visualization Semantics

Protocol Visualization receives the completed analysis and uses `analysis.commands`.

In `VisualizerContainer`:

- it filters load commands and `home` out of the visible step list for the current MVP
- it still uses the unfiltered `commands` array for state reduction
- it tracks a selected command ID
- it calculates `selectedCommandIndex` in the original command array
- it builds `currentCommandsSlice = commands.slice(0, selectedCommandIndex + 1)`
- it calls `constructInvariantContextFromAnalysis`
- it calls `getResultingTimelineFrameFromRunCommands(currentCommandsSlice, invariantContext)`

This means official scrub/jump behavior is state recomputation, not physical interpolation.

Continuous playback is a UI timer that advances the selected command ID. The source of truth remains the command index and the resulting state frame.

For this project:

- Jumping to a step should snap to a computed world snapshot.
- Playing through steps may animate between adjacent snapshots.
- Animation must never become the persistent state source.

## Official State Reduction Pattern

`constructInvariantContextFromAnalysis` builds stable lookup entities:

- labware entities from analysis labware and labware definitions embedded in load commands
- module entities from analysis modules
- pipette entities from analysis pipettes and pipette specs
- liquid entities from analysis liquids
- trash, waste chute, and staging area entities inferred from commands and addressable areas

`getResultingTimelineFrameFromRunCommands` builds initial locations from load commands and then reduces the command slice through `getNextRobotStateAndWarnings`.

Important details:

- `loadPipette` creates pipette mount state.
- `loadModule` creates module slot state.
- `loadLabware`, `loadLid`, and `loadLidStack` create labware stacks.
- labware can be on a slot, module, addressable area, another labware, off deck, system location, waste chute, or stacker hopper.
- `locationSequence` is preferred when available because it encodes official stack/location resolution.
- Flex Stacker maps some slot relations, such as A3 to A4 for stacker storage visualization.
- 96-channel pipettes are displayed as a left/right spanning instrument but remain left-primary in setup semantics.

This is very close to our business-world model: entity registry plus attachment tree plus reducers.

## Current FLEX Twin Studio Alignment

Already aligned:

- FLEX deck cutouts and addressable areas are normalized from local `ot3_standard.json`.
- Cutout fixtures are business entities.
- Multi-cutout fixtures and fixture groups are represented as grouped business entities.
- Addressable areas come from fixture-provided official data instead of hardcoded 12-slot assumptions.
- Labware definitions are normalized from the local shared-data snapshot.
- Labware stores load name, URI, dimensions, well count, first-well summary, tip length, roles, quirks, stacking offsets, and compatible parent labware.
- Module/labware compatibility uses official labware JSON where possible and Protocol Designer allowlists for cases that are not fully encoded in labware definitions.
- Hardware setup and labware setup are separated by policy.
- Hardware mode hides labware/adapter stack visuals without mutating world state.
- Replacing a base layer removes the upper attachment tree, matching physical setup behavior.
- 96-channel dual mount is modeled as one left-primary entity occupying both left and right mount resources.
- Renderer parent/child relationships are projected from business attachments, not manually owned by Three.js.

Partially aligned:

- Labware/module compatibility includes Protocol Designer-derived lists, but should keep being audited against upstream changes.
- Static deck fixture logic uses official cutout fixtures, but fixture asset coverage is not complete.
- Labware catalog is broad but still needs periodic shared-data refresh and tests against all official definitions.
- Official hardware images and labware thumbnails are synced only as local manifests/assets, not as a live source.
- Material/interaction surface semantics are project-defined; this is correct for our renderer, but it is not an Opentrons shared-data concept.

Not yet aligned:

- No official protocol analysis adapter exists in the app.
- No command schema boundary exists for accepting `CompletedProtocolAnalysis` or `ProtocolAnalysisOutput`.
- No reducer exists that converts official `RunTimeCommand` into our `WorldState`.
- No compiler exists that converts official commands into our `ActionSequence`.
- No timeline cursor exists for play, pause, cancel, jump, and snapshot semantics.
- No command text/timeline UI uses official `CommandText` yet.
- No liquid/well state model exists in our world beyond static well summaries.
- No labware offset application layer exists for protocol analysis offsets.
- No motion planner exists for turning semantic moves into gantry/carriage/Z/gripper animation intents.
- No module-local animation interface has been connected to command semantics.
- No recovery/fixit command policy exists. We should reserve the source kind, but not implement recovery yet.

## Proposed Protocol Adapter Architecture

The protocol feature should enter through adapter modules, not through renderer code.

```text
Official analysis document
  -> ProtocolAnalysisAdapter
  -> OfficialCommandNormalizer
  -> CommandToWorldInitializer
  -> CommandToActionSequenceCompiler
  -> ActionTimeline
  -> ActionRunner
  -> WorldState
  -> RenderSnapshot
  -> Renderer adapter
```

### ProtocolAnalysisAdapter

Responsibilities:

- accept `CompletedProtocolAnalysis` or `ProtocolAnalysisOutput`
- validate minimal shape: robot type, result, commands, top-level resources
- expose official IDs as stable external IDs
- collect errors and unsupported command types
- preserve `labwareOffsets`, `commandAnnotations`, and `commandPreconditions`

It should not:

- mutate world state
- calculate 3D paths
- call Three.js

### OfficialCommandNormalizer

Responsibilities:

- normalize official command version differences into a project DTO
- keep original command attached for debugging and future compatibility
- classify commands by family: setup, gantry, pipetting, module, timing, incidental, robot, unknown
- mark visible timeline commands using an official-compatible filter
- attach official command text metadata when available

It should not:

- invent physical facts that are absent from shared-data or analysis
- drop commands only because the current renderer cannot animate them

### CommandToWorldInitializer

Responsibilities:

- build an initial `WorldState` from analysis load/setup commands
- clear or replace the current static setup only when the user chooses protocol sync
- preserve current world state when a protocol is cancelled mid-run
- apply labware offsets as explicit calibration/offset state, not as asset authoring fixes
- create attachment trees from official locations and `locationSequence`

Key location mappings:

- `{ slotName }` -> official cutout/addressable-area fixture anchor
- `{ addressableAreaName }` -> official addressable area anchor
- `{ moduleId }` -> module-owned top interface anchor
- `{ labwareId }` -> labware-owned stack-top anchor
- `offDeck`, `systemLocation`, `wasteChuteLocation`, `inStackerHopper` -> logical anchors

### CommandToActionSequenceCompiler

Responsibilities:

- convert semantic official commands into project `Action[]`
- attach `source.kind = 'protocol'`
- attach `source.externalId = command.id`
- preserve command order
- produce both snap actions and optional presentation hints
- split one official command into multiple internal actions only when the world model requires it

Examples:

- `loadPipette` -> attach tool entity to mount
- `loadModule` -> install module/deck fixture entity into cutout
- `loadLabware` -> attach labware/adapter/lid to addressable area, module, or stack top
- `moveLabware` -> detach and attach labware tree, optionally with gripper presentation
- `pickUpTip` -> update tiprack well state and attach tip representation to pipette nozzle state
- `dropTip` -> detach tip representation and update disposal state
- `aspirate` / `dispense` -> update pipette liquid state and well liquid state
- `moveToWell` / `moveToCoordinates` -> update active tool target transform, with optional motion presentation
- `moveToWell` / `aspirate` / `dispense` -> target labware/well anchors plus official well-location offsets; coordinates are resolved by the project
- `moveToCoordinates` -> target explicit official coordinates because the command semantics are coordinates
- module commands -> update module state and optional module-local animation
- `home` / `retractAxis` -> update mechanism position state

### ActionTimeline

Responsibilities:

- hold current sequence, cursor, and execution mode
- support play, pause, stop, cancel, and jump
- expose current visible command, current action, and percent complete
- separate command index from action index because one command may compile to multiple actions
- support deterministic recompute from sequence start to cursor

Required semantics:

- `play`: execute adjacent actions with animation enabled where supported
- `pause`: stop consuming future actions; keep current world state
- `cancel`: clear pending sequence; keep current world state
- `jump`: recompute/snap to the selected command or action boundary; do not animate historical travel
- `reset/init`: explicit system action that homes or rebuilds world; never implicit on cancel

### MotionPlanner

Responsibilities:

- convert semantic movement actions into animation plans
- use current world attachments, generated anchors, official labware wells, pipette nozzle geometry, mount offsets, labware offsets, and shared-data dimensions
- output presentation plans, not persistent truth
- support ease-in/ease-out and staged movement such as safe-Z, XY travel, Z approach

The motion planner should consume semantic targets such as `entityId + anchorId + offset`, not renderer objects. It may produce device-mm waypoints after anchor resolution. Renderer-specific transforms are produced later by renderer adapters.

The motion planner is downstream of world/action semantics. The same action should still be valid if rendered with no animation.

### Command Text Adapter

Official command descriptions should be reused if practical.

Preferred route:

- adapt `components/src/organisms/CommandText/getCommandData.ts`
- reuse or port `useCommandTextString`
- sync official `command_type_summary` localization files

Fallback route:

- use command type summary for short labels
- show structured command parameters in a project-defined detail panel

Do not hardcode Chinese or English command strings if official resources provide them.

## Command/Event/Action Levels

Keep these levels separate:

1. Official command: `RunTimeCommand`, from Opentrons analysis.
2. Project action: domain mutation for our `WorldState`.
3. Presentation plan: optional animation, clip, highlight, or HUD instruction.
4. Render operation: Three.js or future renderer implementation detail.

Only level 2 mutates our persistent device world.

Level 3 may animate, but cannot own truth.

Level 4 may render, but cannot decide legality, parentage, or protocol state.

## Static Setup And Protocol Setup Relationship

Static setup and protocol execution must share the same world/action model.

Static mode:

- current world state
- no active protocol sequence
- user actions mutate the world one at a time

Protocol sync:

- user explicitly chooses to sync current world to protocol setup
- system clears relevant deck/tool setup
- analysis load/setup commands rebuild the world through actions
- resulting state becomes the starting state for execution

Protocol run:

- current world state
- active protocol-derived action sequence
- interaction policies lock configuration actions
- inspect/HUD interactions may remain available if they do not mutate protected state

Cancel:

- sequence is cleared
- current world is preserved exactly as it is
- optional prompt can offer explicit home/reset/init action

This matches the physical-world intuition: stopping a run does not magically reset hardware unless an explicit command does so.

## Testing Strategy

Before implementing full protocol execution, add tests at these boundaries:

- analysis adapter accepts minimal completed analysis fixture
- unsupported command types are reported, not silently ignored
- load commands build the same attachment tree as manual static configuration
- `locationSequence` wins over ad hoc location inference when present
- 96-channel pipette occupies left and right resources while remaining left-primary
- labware on adapter on module compiles into a deterministic attachment tree
- `moveLabware` preserves or moves child stack according to official command result
- `pickUpTip` changes tiprack well state and pipette tip state
- jump recomputes state without animation
- cancel clears timeline but preserves world
- renderer snapshot after protocol-derived state is identical in structure to static-derived state

These tests should run without Three.js whenever possible. Renderer smoke tests should only validate projection and picking boundaries.

## Implementation Stages

Stage 1: schema and adapter boundary

- define local protocol analysis DTO types or import type-compatible shapes
- add adapter validation
- add command classifier and visible-step filter
- add official command text synchronization plan

Stage 2: setup command world initializer

- implement `loadPipette`, `loadModule`, `loadLabware`, `loadLid`, `loadLidStack`, `loadLiquid`
- add tests comparing protocol-derived setup with manual setup
- apply labware offsets as explicit state

Stage 3: action timeline

- implement sequence cursor
- implement play/pause/cancel/jump semantics in snap mode
- add deterministic replay tests

Stage 4: first motion-capable commands

- compile `moveToWell`, `moveToCoordinates`, `home`, `retractAxis`
- add presentation plans for gantry/carriage/tool movement
- keep snap mode as the reference truth

Stage 5: liquid and tip state

- add well state and tip state
- compile `pickUpTip`, `dropTip`, `aspirate`, `dispense`, `airGapInPlace`, `blowout`
- connect HUD well/liquid inspection

Stage 6: module and gripper behaviors

- compile module state commands
- support entity-local GLB clips for lids/latches/jaws
- support `moveLabware` using gripper presentation while preserving official final state

## Open Questions

- Whether to import official shared-data/command TypeScript types directly or maintain a small local protocol DTO to avoid pulling the full monorepo package graph.
- Whether to port official `CommandText` as a local utility or depend on an extracted package.
- How much of `step-generation` to reuse directly. It is excellent for state reduction, but our world model is different and should remain renderer/business independent.
- How to represent detailed well liquid state efficiently for large labware while keeping 3D geometry lightweight.
- Whether protocol analysis should run only through an installed Opentrons backend, or whether a bundled offline analyzer is worth building later.

## Decision

Use official Opentrons analysis as the protocol source of truth.

Use local shared-data snapshots for deterministic offline static facts.

Use FDT anchors and `WorldState` as the motion source of truth. Official analysis coordinates are validation/fallback data except for commands whose official semantics are coordinates.

Do not let protocol visualization bypass the business world. Official commands must be adapted into project actions, actions must mutate `WorldState`, and renderers must consume the resulting render snapshot.

