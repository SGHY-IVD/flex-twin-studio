# Framework Boundaries

This project is a device digital-twin framework with FLEX as the first production device package.

The framework separates stable common behavior, finite renderer backends, and variable device facts.

## Package Model

```text
Application Shell
  UI, desktop shell, user workflows, language, panels

Device Package
  device facts, asset contracts, anchors, rules, actions, source adapters

Kernel Core
  world state, action sequences, rules, attachments, projection contracts

Renderer Package
  renderer runtime interface + renderer adapter + concrete engine
```

## Kernel Core

Kernel code belongs under `src/kernel`.

The kernel may define:

- entity and anchor contracts
- attachment and occupancy primitives
- transform resolution
- action and action sequence contracts
- generic rule execution
- generic validation infrastructure
- render snapshot contracts
- presentation plan contracts
- renderer runtime contracts

The kernel must not import:

- Opentrons shared-data
- FLEX device files
- protocol analysis objects
- Three.js or any rendering engine
- React UI state

If a concept only makes sense for one device, one lab domain, or one renderer engine, it does not belong in the kernel.

## Device Packages

Device packages belong under `src/devices/<device-id>`.

A device package may define:

- device entity types
- anchor layout and coordinate transforms
- asset manifests, generated placeholder policy, and fallback bounds
- material and surface naming conventions
- placement and compatibility rules
- package-specific validators
- action handlers for device mechanisms
- external action-source adapters
- default worlds and presets

FLEX may use Opentrons shared-data aggressively because FLEX is an Opentrons device package. That dependency must remain inside the package or an explicit Opentrons adapter.

## Renderer Packages

The current renderer implementation lives under `src/runtime/three`.

Future renderer packages may be organized as:

```text
src/renderers/three
src/renderers/playcanvas
src/renderers/babylon
```

This directory split is not required until more than one backend exists. The important boundary is the renderer runtime interface.

A renderer package may define:

- scene and camera lifecycle
- engine object reconciliation
- asset loading
- material implementation
- picking and surface hit extraction
- highlight and presentation playback
- engine capability reporting

A renderer package must not define:

- placement legality
- protocol interpretation
- device stack rules
- direct world mutation
- business parent-child ownership
- expected-missing-asset policy

Renderer fallback is for unexpected load or engine failures. Expected missing visual artwork belongs to the asset pipeline, where official data and project conventions generate valid placeholder `.blend` and `.glb` assets before runtime.

## Asset Pipeline

The asset pipeline is a build-time boundary between device packages and renderer packages.

It may:

- sync or consume official Opentrons shared-data snapshots
- generate `.blend` source templates from official dimensions and project conventions
- export `.glb` build artifacts through Blender CLI
- inspect GLB node, mesh, material, and clip metadata
- generate asset catalog or manifest data
- run schema and asset validation gates

It must not:

- derive business placement facts from mesh vertices
- redefine official Opentrons schemas
- bypass device package rules
- add renderer-specific legality checks
- require authors to maintain duplicate hand-written JSON for facts that can be generated

The detailed contract is defined in `docs/ASSET_PIPELINE_CONTRACT.md`.

## Application Shell

Application code belongs under `src/app` and desktop shell code belongs under `src/main`.
