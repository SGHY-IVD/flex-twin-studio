# FLEX Twin Studio Framework Overview

This document is the architecture checkpoint for the clean FLEX digital twin line of work.

It exists so a person or agent can enter the repository, understand the boundaries, and make changes without reintroducing the historical mixed renderer/business code path.

## One Sentence

FLEX Twin Studio is an official-data-driven digital twin framework where Opentrons shared-data defines static physical facts, the official Opentrons analyzer defines dynamic protocol facts, the project kernel owns world state and semantic actions, and renderer adapters only display logical render snapshots.

## Current Product Shape

The first product target is a static Opentrons FLEX configuration studio:

- show a FLEX device in 3D
- configure deck hardware, modules, adapters, labware, tip racks, pipettes, and gripper state
- validate placement and stacking against official data where available
- keep runtime rendering replaceable
- keep protocol playback and motion out of v0 until the action boundary is ready

This is not a protocol player yet. Protocol analysis will later compile into the same project action sequence model used by UI actions and demo actions.

## Core Mental Model

```text
Official static facts: Opentrons shared-data
Official dynamic facts: Opentrons protocol analyzer
  -> FLEX adapters
  -> WorldState + Semantic ActionSequence
  -> AnchorResolver / RuleEngine
  -> RenderSnapshot / PresentationPlan
  -> Renderer adapter, currently Three.js
```

The short rule is:

```text
shared-data defines static facts.
official analyzer defines protocol facts.
WorldState defines current device state.
Actions define device intent.
Anchors define semantic motion targets.
.blend defines editable visuals.
GLB is build output.
Renderer displays snapshots.
```

## Static And Dynamic Truth

The project has two upstream truth sources:

- Static truth comes from Opentrons shared-data: deck geometry, cutouts, addressable areas, labware dimensions, wells, tip lengths, stacking offsets, roles, quirks, and compatibility facts when encoded upstream.
- Dynamic protocol truth comes from the official Opentrons analyzer: valid protocol structure, command order, setup resources, command params/results, analysis errors, runtime parameters, and protocol-generated resource IDs.

FLEX Twin Studio owns the projection layer between these official facts and the 3D digital twin:

```text
shared-data -> entities, anchors, rules, asset templates
official analysis -> semantic actions and timeline state
semantic actions + anchors -> device-mm motion targets
device-mm render snapshot -> renderer-specific transforms
```

Do not reimplement Opentrons protocol analysis. Python API behavior, protocol engine command expansion, validation, and official command ordering belong upstream.

Do not treat official analysis coordinates as the normal animation source. Protocol commands should compile to semantic actions such as `pipette.aspirate`, `pipette.dispense`, `pipette.pickUpTip`, or `gripper.moveLabware` that target entity anchors and optional offsets. The project then resolves those anchors against the current `WorldState`.

Official coordinates may still be used when the command itself is coordinate-based, such as `moveToCoordinates`; as validation data to compare against project-resolved coordinates; or as a fallback when a command lacks semantic location information.

## Layer Map

```text
Application Shell
  React UI, Electron shell, workflows, language, panels

Device Package
  FLEX facts, Opentrons adapters, assets, anchors, rules, validators, action handlers

Kernel Core
  entities, anchors, attachments, transforms, action sequences, rule execution, validation, render projection

Renderer Runtime
  Three.js scene lifecycle, object reconciliation, picking, materials, shadows, asset loading

Asset Pipeline
  official data sync, Blender templates, GLB export, inspection, generated catalogs, audits
```

## Kernel

The kernel lives under `src/kernel`.

It may know about generic physical concepts:

- entities
- anchors
- attachments
- occupancy
- transforms
- action sequences
- rule execution
- validation
- render projection
- renderer runtime contracts

It must not know about:

- Opentrons shared-data
- FLEX-specific slot names or fixtures
- React UI state
- Three.js classes
- protocol analysis payloads

## Device Package

The FLEX package lives under `src/devices/flex`.

It owns variable device facts:

- Opentrons shared-data adapters
- deck and fixture interpretation
- tool mount groups
- module, adapter, labware, tip rack, and lid rules
- FLEX-specific validators
- asset registrations and image manifests
- future protocol-analysis-to-action compilers

FLEX may intentionally follow Opentrons concepts such as deck state, addressable areas, labware stacks, wells, modules, and protocol commands. Those concepts stay in the FLEX package or explicit Opentrons adapters, not in the kernel.

## Renderer Runtime

The current renderer lives under `src/runtime/three`.

Renderer code may:

- create cameras, lights, controls, and shadows
- load GLB assets
- reconcile `RenderSnapshot` data into engine objects
- implement picking and highlight behavior
- apply material tokens and renderer-specific visual style

Renderer code must not:

- decide placement legality
- mutate `WorldState`
- know protocol semantics
- own business parent-child relationships
- use runtime cubes for expected missing official artwork

Future renderer packages can be added as adapters without changing the business model:

```text
src/renderers/three
src/renderers/playcanvas
src/renderers/babylon
```

The directory split is optional until more than one backend exists. The important boundary is the renderer runtime interface.

## Runtime Loop

```text
User input
  -> renderer hit extraction
  -> InteractionSystem
  -> UserIntent
  -> IntentDispatcher
  -> Action
  -> ActionRunner
  -> RuleEngine
  -> WorldState mutation
  -> projectWorldToRender
  -> RenderSnapshot
  -> RenderEcsThreeAdapter
```

UI components should emit intents. They should not directly mutate the world.

Renderer objects should emit hit information. They should not decide business meaning.

Actions are the only planned mutation path. Protocol playback, demo commands, screen interactions, and future digital-human interactions should all enter through actions.

Camera changes are presentation output, not world mutation. Interaction, UI, and action systems may emit camera intents, but `SemanticCameraDirector` resolves those into `device-mm` camera frames for renderer adapters.

## Business ECS

The business ECS is a device-centered entity system rather than a generic game ECS.

Core objects:

- `WorldState`: the current state of the device world
- `Entity`: a physical or logical object in the world
- `Anchor`: an install point, stack point, mount point, or future handoff point
- `Attachment`: an entity occupying an anchor
- `Registry`: definitions, assets, bounds, capabilities, and labels
- `RuleEngine`: legality of actions and placements
- `RenderSnapshot`: renderer-facing projection of the world

The source of truth is business state, not Three.js object hierarchy.

Render parent-child relationships are generated from business attachments. For example, a labware attached to an adapter becomes a renderer child of the adapter because the world says it is attached there, not because code manually calls a renderer parenting API.

## Coordinate And Attachment Rule

Every attached entity resolves through an anchor chain:

```text
entity.anchorId
  -> anchor.ownerId world transform
  -> anchor local transform
  -> entity local transform
  -> visual transform
```

For normal installed assets, entity local transform should usually be zero. The asset's semantic root empty represents the install point. Mesh geometry sits under that root.

Do not fix coordinate issues by moving mesh geometry away from its semantic root. Fix the official-data adapter, anchor transform, asset root, or documented calibration offset.

## Official Data Boundary

Official Opentrons data is the only source of physical truth for Opentrons facts when available.

Use official data for:

- labware dimensions
- wells
- labware roles and quirks
- tip lengths
- deck cutouts and addressable areas
- cutout fixtures
- stacking offsets
- module and adapter compatibility when encoded upstream

Project-owned data is only for projection and runtime behavior:

- GLB asset paths
- material archetypes
- interaction surfaces
- UI categories and presentation details
- generated catalog metadata
- action sequence contracts
- renderer style tokens

Do not duplicate official schemas. Adapt official data into project contracts instead.

## Asset Pipeline

The asset pipeline is intentionally build-time-heavy.

```text
official shared-data
  -> Blender template generator
  -> .blend editable source
  -> Blender CLI export
  -> .glb build artifact
  -> GLB inspection
  -> generated asset catalog
  -> schema and asset audits
  -> runtime loading
```

Key ownership:

| Artifact | Owner | Meaning |
| --- | --- | --- |
| `.blend` | asset author | editable source of mesh, material slots, empties, local clips |
| `.glb` | build pipeline | renderer artifact exported from `.blend` |
| official JSON | Opentrons | physical facts |
| generated manifests | tools | derived catalog data |
| project schemas | project | contracts for project-owned data |

Existing `.blend` files are protected source assets. Template generators should create missing files and skip existing files unless forced. Future framework changes should be applied through non-destructive migration tools.

Expected missing artwork should become generated placeholder `.blend` and `.glb` files before runtime. Runtime fallback is only for unexpected loading or engine failures.

## Material System

Materials serve two roles:

- visual style
- semantic surfaces for interaction and presentation

Official Opentrons data does not define material semantics, so material archetypes are project-owned.

Rules:

- material names should be semantic, stable, and cataloged
- textures may be embedded in GLB for now
- semantic material slots should remain even when textures are used
- authors may use fewer predefined material slots
- authors should not invent new slots directly inside Blender without updating the archetype catalog and tests

This lets the renderer change visual style without breaking interaction semantics.

## Testing Strategy

Most bugs should be caught before visual inspection.

The project should test:

- official data adapters
- kernel attachment and transform behavior
- render tree consistency
- interaction policy and mode locks
- device placement and stacking rules
- static configuration validation
- asset inspection and material naming
- schema validation for project-owned data

When a bug appears visually, first ask whether the equivalent business rule or render snapshot can be tested without opening the renderer.

## Current State

Implemented or partially implemented:

- device-centered kernel contracts
- attachment and transform resolution
- render snapshot projection
- Three.js renderer adapter
- static FLEX world creation
- official deck and labware adapters
- module, adapter, labware, tip rack, and lid stack rules
- interaction targets and setup policy
- bilingual app copy foundation
- material archetype catalog
- GLB inspection and asset audit tools
- Blender labware template generation and GLB export wrappers
- test coverage for core placement, transform, interaction, official data, and asset rules

Intentionally deferred:

- protocol analysis execution
- motion and action timeline playback
- gripper handoff and pipette tip state
- room and digital-human layer
- product-grade visual design polish
- full strict cleanup of legacy hand-authored GLB material names
- batch `.blend` migration tooling

## Frozen Boundaries

Do not blur these boundaries in new work:

- business facts do not come from mesh vertices
- renderer code does not mutate world state
- UI code does not duplicate rule logic
- protocol analysis compiles into project actions before mutation
- expected missing assets are generated before runtime
- project schemas constrain project-owned data only
- official Opentrons data remains upstream fact data

## Common Commands

```powershell
pnpm install
pnpm.CMD run test
pnpm.CMD run build
pnpm.CMD run schemas:audit
pnpm.CMD run assets:audit
pnpm.CMD run assets:inspect:write
pnpm.CMD run labware:template -- --load-name opentrons_flex_96_tiprack_200ul
pnpm.CMD run assets:export:glb -- --blend assets/source/blender/labware/opentrons_flex_96_tiprack_200ul.blend --out assets/models/labware/opentrons_flex_96_tiprack_200ul.glb
```

## How To Start A New Task

1. Read this file.
2. Read `docs/AGENT_WORKFLOW.md`.
3. Read the contract for the layer being changed.
4. Run `pnpm.CMD run test`.
5. State the layer being edited.
6. Keep tests and docs with architecture changes.

If a change does not clearly belong to a layer, stop and define the boundary before implementing it.
