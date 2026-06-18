# FLEX Twin Studio

FLEX Twin Studio is a clean-room digital-twin framework and static configuration workbench for Opentrons FLEX.

The first release target is a static FLEX configuration simulator: users can inspect the device, configure deck hardware, place modules, adapters, labware, tip racks, pipettes, and gripper hardware, and validate the resulting device state against official Opentrons data where available.

The project is intentionally architecture-first. Protocol analysis, motion playback, room scenes, and digital-human interaction are future action sources, not separate simulation systems.

```text
Official Opentrons shared-data
  -> FLEX device package adapters
  -> WorldState and RuleEngine
  -> RenderSnapshot
  -> Renderer adapter, currently Three.js
```

## Core Rule

```text
Official data defines facts.
WorldState defines current device state.
.blend defines editable visuals.
GLB is build output.
Renderer displays snapshots.
```

Do not add feature logic directly to Three.js, React state, or asset files. Add a contract or registry entry first, then implement through the correct adapter.

## Current Scope

Included in v0:

- static FLEX 3D workbench
- device-centered business ECS
- official Opentrons deck and labware data adapters
- module, adapter, labware, tip rack, and lid stack rules
- setup interaction policy and mode locks
- Three.js renderer adapter
- material archetype and asset audit contracts
- Blender template and GLB export tooling
- tests for core state, placement, interaction, official-data adapters, and asset rules

Not included yet:

- protocol analysis execution
- motion or timeline playback
- gripper handoff and pipette tip state
- room and digital-human layer
- final product visual polish

## Commands

```powershell
pnpm install
pnpm.CMD run test
pnpm.CMD run build
pnpm.CMD run dev
pnpm.CMD run pack
```

Useful validation commands:

```powershell
pnpm.CMD run schemas:audit
pnpm.CMD run assets:audit
pnpm.CMD run assets:inspect:write
```

Blender asset tooling:

```powershell
pnpm.CMD run labware:template -- --load-name opentrons_flex_96_tiprack_200ul
pnpm.CMD run assets:export:glb -- --blend assets/source/blender/labware/opentrons_flex_96_tiprack_200ul.blend --out assets/models/labware/opentrons_flex_96_tiprack_200ul.glb
```

## Start Here

Read these first:

- `docs/FRAMEWORK_OVERVIEW.md`
- `docs/AGENT_WORKFLOW.md`
- `docs/FRAMEWORK_BOUNDARIES.md`
- `docs/KERNEL_ARCHITECTURE.md`
- `docs/ASSET_PIPELINE_CONTRACT.md`

For multi-agent work, every agent should state the layer it is editing before changing files.
