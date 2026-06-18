# Clean Repository Initialization

This repository is the clean start for FLEX Twin Studio.

The previous local prototypes were useful exploration work. This repository should only carry forward the framework, contracts, tests, assets, and official-data adapters that match the current architecture.

## Project Name

Product name: `FLEX Twin Studio`

Repository slug: `flex-twin-studio`

Package name: `flex-twin-studio`

The name is intentionally product-shaped rather than implementation-shaped. The framework can later support protocol playback, action timelines, room scenes, screen interaction, and device-specific packages without renaming the app again.

## Initialization Goal

The first clean commit should establish:

- a buildable Electron/Vite/React app
- the static FLEX configuration workbench
- the kernel/device/renderer boundary
- official Opentrons data snapshot adapters
- asset authoring and validation rules
- a test suite that protects core state and placement logic
- documentation that lets future agents work independently

The first clean commit should not include:

- old packed applications
- `dist` output
- `release` output
- `node_modules`
- exploratory project folders
- obsolete protocol-simulator branches
- stale screenshots or smoke-test leftovers
- old `.git` history from the prototype repository

## Carried Forward

These paths are intended to be carried into the clean repository:

| Path | Reason |
| --- | --- |
| `src/kernel` | framework contracts, attachment, actions, rules, validation, render projection |
| `src/devices/flex` | first device package and Opentrons adapters |
| `src/runtime/three` | current renderer backend |
| `src/app` | v0 application shell and static configuration UI |
| `src/main` | Electron shell |
| `shared-data` | local official Opentrons data snapshot used by adapters and tests |
| `assets/models` | current GLB runtime assets |
| `assets/labware-images` | official or synced thumbnails used by library UI |
| `assets/hardware-images` | hardware thumbnails used by library UI |
| `assets/material-archetypes` | project-owned material slot catalog |
| `assets/generated` | generated asset inspection data |
| `schemas` | project-owned schema contracts |
| `tests` | executable boundary checks |
| `tools` | sync, audit, Blender template, export, and test tooling |
| `docs` | architecture and workflow contracts |

## Excluded

These paths must stay out of the clean commit:

| Path | Reason |
| --- | --- |
| `.git` from prototype | old history is intentionally discarded |
| `node_modules` | dependency installation output |
| `dist` | build output |
| `release` | packaged app output |
| `.tmp` | transient test/dev output |
| `*.tsbuildinfo` | TypeScript cache |
| `*.log` | transient logs |

## Dependency Rule

Use the lockfile already in the repository.

```powershell
pnpm install
```

Do not update dependency versions in the initialization commit unless a clean build requires it.

## Validation Gate

Before the first commit, run:

```powershell
pnpm.CMD run test
pnpm.CMD run build
pnpm.CMD run schemas:audit
pnpm.CMD run assets:audit -- --quiet
```

`assets:audit:strict` is allowed to fail during the first clean commit if the failure is only from known historical hand-authored material or mesh names. Strict cleanup should be a follow-up migration task.

## GitHub Creation Plan

Recommended remote:

```text
SGHY-IVD/flex-twin-studio
```

Suggested first commit message:

```text
Initialize FLEX Twin Studio clean architecture
```

Suggested repository description:

```text
Official-data-driven Opentrons FLEX digital twin framework and static configuration studio.
```

## Post-Initialization Tasks

After the clean repository exists, assign future work by layer:

- product/UI agent: static configuration UX and bilingual copy
- kernel agent: action sequence and world mutation contracts
- official-data agent: Opentrons shared-data sync and adapter audits
- asset-pipeline agent: Blender templates, GLB export, material audits, migrations
- renderer agent: Three.js visual quality, picking, shadows, and renderer capability checks
- test agent: regression tests for world state, render snapshots, and policy locks

Do not start protocol playback until the action sequence contract and static world validation remain stable through another iteration.

## Non-Negotiable Rules

- Official data defines Opentrons physical facts.
- Project schemas constrain project-owned data only.
- `.blend` files are protected source assets.
- `.glb` files are build artifacts.
- Renderers consume snapshots and do not mutate business state.
- UI emits intents and does not bypass actions or rules.
- Known missing artwork is generated before runtime, not hidden by runtime cubes.
- Protocol analysis will compile into project actions before it changes `WorldState`.
