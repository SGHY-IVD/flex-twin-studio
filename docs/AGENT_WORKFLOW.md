# Agent Workflow

This repo is designed for parallel agent work.

## Architecture Constitution

The project is a digital-twin framework proven through the Opentrons FLEX device package.

Stable, predictable common behavior belongs in the kernel:

- entities, anchors, attachments, occupancy, and transforms
- action sequences, action execution, and world-state mutation
- rule execution, validation boundaries, and render projection
- logical render snapshots and presentation plans

Finite rendering backends belong in renderer packages:

- renderer contracts and adapters
- Three.js, PlayCanvas, Babylon, WebGPU, or future engines
- model loading, materials, picking, shadows, and engine-specific presentation

Variable device facts belong in device packages:

- device structure, coordinates, anchors, assets, and material conventions
- device-specific stack, placement, compatibility, and validation rules
- device action handlers and external action-source compilers
- protocol, script, demo, screen, or operator-event adapters

Opentrons is an important reference architecture, not the kernel boundary. Device packages may intentionally model themselves after Opentrons concepts such as deck state, addressable areas, labware stacks, wells, modules, and protocol commands. Those concepts must still enter the app through a device package or adapter and become project `ActionSequence` data before mutating `WorldState`.


## Contract Docs

Read the contract that matches your layer before editing:

- `docs/FRAMEWORK_BOUNDARIES.md` for package ownership and dependency direction
- `docs/SCHEMA_DRIVEN_STRATEGY.md` for JSON Schema, data manifests, validation, and adapter boundaries
- `docs/KERNEL_ARCHITECTURE.md` for world/action/render projection architecture
- `docs/ACTION_SYSTEM_CONTRACT.md` for project actions and sequences
- `docs/ACTION_SOURCE_ADAPTERS.md` for protocol, demo, screen, and system source adapters
- `docs/DEVICE_PACKAGE_CONTRACT.md` for device packages
- `docs/RENDERER_CONTRACT.md` and `docs/RENDERER_RUNTIME_INTERFACE.md` for renderer backends
- `docs/INTERACTION_SYSTEM_CONTRACT.md` for picking, targets, intents, and policy
- `docs/CAMERA_SYSTEM_CONTRACT.md` for guided camera presets, priorities, constraints, and renderer adapters
- `docs/MATERIAL_SYSTEM_CONTRACT.md` for material slots, material tokens, renderer style, and surface semantics
- `docs/RULE_ENGINE_CONTRACT.md` for legality boundaries
- `docs/ASSET_AUTHORING_AND_VALIDATION.md` for GLB naming, semantic roots, mesh/material rules, and asset audit commands
- `docs/ASSET_ANCHOR_CONTRACT.md` for semantic anchors, generated anchor groups, anchor catalogs, and motion target rules
- `docs/ASSET_PIPELINE_CONTRACT.md` for `.blend` source ownership, GLB export, generated placeholders, catalog generation, and CI gates
- `docs/PRESENTATION_PLAN_CONTRACT.md` for animation and visual performance boundaries
- `docs/TESTING_STRATEGY.md` for validation expectations
- `docs/OFFICIAL_PROTOCOL_ANALYSIS_ALIGNMENT.md` for Opentrons protocol analysis alignment

## Start Checklist

1. Read `README.md`.
2. Read the contract doc for your target layer.
3. Run `pnpm.CMD run test`.
4. State which layer you are editing.

## Layer Ownership

| Layer | Primary Files |
| --- | --- |
| Kernel contracts | `src/kernel/contracts/` |
| Actions | `src/kernel/actions/`, device package action modules |
| Rules | `src/kernel/rules/`, device package rule modules |
| Camera | `src/kernel/camera/`, renderer camera adapters |
| Device package | `src/devices/*/` |
| Renderer backend | `src/runtime/three/` |
| App UI | `src/app/` |
| Desktop shell | `src/main/` |

## Hard Rules

- Do not create a renderer-specific business system.
- Do not mutate `WorldState` directly from UI.
- Do not add protocol-specific branches to renderer code.
- Do not encode runtime state or action legality in asset material names.
- Do not use runtime primitive fallback to represent known missing assets; generate placeholder GLB assets during the asset build pipeline.
- Do not hand-write generated asset manifests or catalogs when the data is supposed to come from official data and GLB inspection.
- Do not edit generated GLB files directly; edit the `.blend` source or the generator that creates it.
- Do not place device-specific facts in the kernel.
- Do not let external protocol models mutate `WorldState` directly; compile them into project actions first.
- Do not add a new action source without a compiler boundary to `ActionSequence`.
- Do not add a new renderer backend without implementing the renderer runtime contract.
- Do not add new architecture boundaries without updating the matching contract doc.
- Do not make a renderer adapter understand Opentrons, FLEX, labware, or protocol semantics.
- Do not add disk/external JSON data without a matching schema or an explicit migration note.
- Keep tests with architecture changes.

## Definition Of Done

- `pnpm.CMD run test` passes.
- `pnpm.CMD run build` passes for app-level work.
- Docs are updated for contract changes.
- Missing assets degrade gracefully.

For asset-pipeline work, "missing assets degrade gracefully" means expected missing visual artwork is represented by a generated placeholder GLB before runtime. Renderer fallback is only for unexpected loading or engine failures.
