# Kernel Architecture

The project is a device digital-twin framework. FLEX is the first device package, not the kernel itself.

## Architecture Principle

The framework extracts stable, predictable common behavior and leaves variable device facts in device packages.

- `Kernel` contains stable physical-world abstractions: entities, anchors, attachments, transforms, action sequences, rules, validators, render projection, camera frames, and presentation contracts.
- `Renderer packages` implement finite rendering backends: Three.js now, and possible PlayCanvas, Babylon, WebGPU, or future adapters later.
- `Device packages` contain variable device facts: structure, appearance, assets, coordinates, stack rules, compatibility rules, action handlers, and external action-source compilers.

Opentrons is a strong reference architecture for laboratory devices. Future device packages may deliberately adapt themselves toward Opentrons-style concepts such as deck state, addressable areas, labware stacks, wells, modules, and protocol commands when that helps. This is a device-package strategy, not a kernel dependency.

```text
External protocol or device model -> Device adapter -> Semantic ActionSequence -> WorldState -> RenderSnapshot -> Renderer package
```

## Layers

```text
Device Package
  registers entity types, anchors, assets, rules, default world

Kernel
  WorldState, Entity, Anchor, Action, Rule, Registry, PresentationPlan, RenderECS

Scene Preset
  optional authored room/camera/light/marker data for future immersive scenes

Application
  React UI, user intents, panels, configuration workflows

Renderer Runtime
  Three.js runtime and RenderECS adapter
```

## Core Loop

```text
User intent
  -> InteractionSystem
  -> Action
  -> ActionRunner
  -> RuleEngine
  -> WorldState
  -> projectWorldToRender
  -> RenderSnapshot
  -> RenderEcsThreeAdapter
```

## Ownership

`WorldState` owns persistent facts:

- entities
- anchors
- attachments through occupied anchors
- entity-to-anchor binding through `entity.anchorId`
- parent ownership through `anchor.ownerId`
- current mode
- selection

`Registry` owns catalog facts:

- entity type definitions
- asset bindings
- default bounds and colors
- capabilities

`RuleEngine` owns legality:

- what can be placed where
- what can stack
- what can mount
- what action is allowed in a state

`DeviceConfigurationValidator` owns world integrity checks:

- missing active device references
- missing anchor owners
- broken anchor occupancy references
- entity-anchor back-reference mismatches
- entity parent mismatch against the attached anchor owner
- unsupported entity kind on an occupied anchor
- invalid module/adapter/labware stack order
- missing parents
- attachment cycles

Device packages may wrap the kernel validator with package-specific checks. FLEX uses `FlexStaticConfigurationValidator` for:

- official cutout fixture `mayMountTo` checks
- fixture-provided addressable area completeness
- grouped fixture completeness through `fixtureInstanceId`
- official labware URI, kind, dimensions, and well-count consistency

These checks intentionally live in the FLEX package, not in the kernel. The kernel should stay device-neutral.

`PresentationPlan` owns optional visual performance:

- GLB clip playback
- local mechanism animation
- highlight and ghost feedback
- marker-based attach/detach events

`RenderECS` owns renderer input:

- transforms
- renderables
- materials
- selectable targets

`SemanticCameraDirector` owns engine-agnostic camera intent resolution:

- virtual camera presets
- target resolution from device references, selections, entity anchors, and action cues
- priority and manual override policy
- constrained `device-mm` camera frames for renderer adapters

The camera director reads world-derived targets and action cues, but it never mutates `WorldState`.
`InteractionSystem` owns input meaning:

- inspectable renderer hits
- interaction targets
- user intents
- UI state transitions
- action emission from UI events

`InteractionPolicySystem` owns setup availability:

- current configuration mode
- labware stack setup vs hardware setup
- run/inspect locks
- policy-derived placement anchors
- stack-top traversal for module -> adapter -> labware chains
- remove availability by entity domain
- render-time entity visibility for setup modes

The policy system does not replace `RuleEngine`; it filters what the user may do in the current workflow before an action is emitted.

Mode-specific visibility is a projection concern. For example, `hardware-setup` hides labware stack entities in `RenderSnapshot` while leaving them in `WorldState`.

## Business ECS Attachment Model

The business ECS is the source of truth. Render parent-child relationships are generated projections of business attachment state.

An entity may be free-standing or attached:

- Free-standing entity: `entity.parentId` is empty and `entity.anchorId` is empty. Its `entity.transform` is an absolute `device-mm` or `world-mm` transform.
- Attached entity: `entity.anchorId` points to an anchor. The anchor owns the physical install point, and `entity.transform` is a local offset from that anchor. Most attached entities use `{ x: 0, y: 0, z: 0 }`.
- The render parent of an attached entity is derived from `world.anchors[entity.anchorId].ownerId`.
- `entity.parentId` may mirror the anchor owner for inspection and simple traversal, but `anchorId` is the authoritative attachment foreign key.

Anchors are local to their owner:

- `anchor.ownerId` points to the entity that owns the mount point.
- `anchor.transform` is local to the owner entity.
- `anchor.occupiedBy` points to the entity attached there, if any.
- Stack anchors such as `stack:<entityId>` are owned by the entity they sit on.

All attachment mutations go through the kernel attachment functions:

- `attachEntityToAnchor`
- `moveEntityToAnchor`
- `detachEntityFromAnchor`
- `removeEntityTree`

Feature actions may compose these primitives into atomic setup operations, such as replacing an entity at its existing anchor.

Replacing an attached entity removes that entity's attachment tree before placing the replacement at the same anchor. This is the default physical setup behavior: changing the base layer clears the layers sitting on top of it. In FLEX setup, modules are the hardware layer; adapters, labware, tip racks, and lids are labware stack layers.

Feature code must not manually synchronize `parentId`, `anchorId`, and `anchor.occupiedBy`.

## Transform Resolution

`TransformResolver` is the only business-side system that calculates absolute positions.

It resolves:

- entity world transforms
- entity visual transforms
- anchor world transforms
- anchor visual transforms
- local transforms needed by render snapshots

The resolver follows anchor bindings first:

```text
entity.anchorId
  -> anchor.ownerId world transform
  -> anchor local transform
  -> entity local transform
```

For primitive placeholders, `entity.bounds.center` is a visual offset, not a placement origin. GLB asset roots are placed at the resolved entity transform; mesh children inside the asset should already be offset under the semantic root empty.

This model lets a moved parent carry its attached children without rewriting child coordinates. It is the same rule used for deck stacking, tool mounts, gripper-held objects, and future animated hardware parts.

## Semantic Actions And Anchors

Actions should describe device intent, not renderer operations.

Good action targets are semantic:

```text
labware plate-1, well A1, bottom, offset z +1 mm
tiprack tips-1, well H12, top
labware plate-1, gripper grip-center
deck slot B2, placement origin
module thermocycler-1, lid hinge
```

Bad action targets bypass the architecture:

```text
set Three object position to x/y/z
parent this mesh to that mesh
animate to official analysis coordinate without resolving current WorldState
```

The action pipeline should be:

```text
semantic action
  -> target entity + target anchor + optional offset
  -> TransformResolver / future AnchorResolver
  -> device-mm target transform
  -> PresentationPlan / MotionPlan
  -> RenderSnapshot
  -> renderer adapter
```

Coordinates are still produced, but they are produced inside the business coordinate system after resolving current attachments, labware offsets, tool geometry, and official shared-data anchors. Renderer adapters then convert device-mm transforms into engine-specific transforms.

This makes protocol-derived actions, project demo actions, screen actions, home/reset actions, and future avatar actions share the same target language. It also keeps the renderer replaceable.

Official protocol analysis coordinates are not the normal kernel input. They may be used only when the command semantics are coordinate-based, when semantic location data is missing, or when validating that project-resolved coordinates remain close to upstream analysis output.

## Non-Negotiable Rules

- Three.js does not decide business legality.
- Three.js does not own business parent-child relationships.
- Feature code must not call renderer object parenting APIs.
- Renderers consume `RenderSnapshot`; they do not read or mutate `WorldState`.
- React state does not become the source of device truth.
- UI components emit `UserIntent`; they do not directly perform business mutation.
- UI components render policy results; they do not duplicate placement or removal rules.
- Protocol analysis, demo actions, and user actions all enter through action sequences.
- Small entity-local animations are presentation, not domain truth.
- Device-specific facts belong in a device package.
- Authored room, camera, light, and marker facts belong in scene presets. They may place a device world, but they must not own device state.
- Official Opentrons protocol commands must be compiled into project actions before they mutate `WorldState`.
- Renderer adapters must remain protocol- and device-agnostic.

## Current Static Boundary

The static simulator now models:

- official FLEX cutouts and cutout fixtures
- official addressable areas and D4 extension/staging targets
- thermocycler-style multi-cutout fixture groups
- module/adapter/labware/tip rack/lid stack relationships
- focused official labware definitions with dimensions, well count, first-well summary, and tip length

The static simulator intentionally does not yet execute:

- protocol analysis
- action sequences
- pipette, gantry, gripper, or module motion
- run-time error recovery

Those future systems should enter through action-sequence interfaces and mutate the same `WorldState` model rather than creating a parallel simulation state.
