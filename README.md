# FLEX Twin Studio

当前交接｜[双模块装配开发进度、完整快照与接手方式](docs/handoffs/FLEX_DECK_ASSEMBLY.md)

当前开发交接（R12.5）｜[硬件精修、构建与实拍缺口](docs/handoffs/FLEX_LAB_R12_5.md) · [网格与材质制作标准](docs/FLEX_MESH_AND_FINISH_STANDARD.md) · [R12.4 基线](docs/handoffs/FLEX_LAB_R12_4.md)

FLEX Twin Studio is a clean-room digital-twin framework and static configuration workbench for Opentrons FLEX.

Web demo target: `https://sghy-ivd.github.io/flex-twin-studio/`

The immersive Flex Lab workbench has its own Pages target at `https://sghy-ivd.github.io/flex-twin-studio/flex-lab/`. It opens in first person with an interactive deck and loads models on demand. [Build and publish the lab](workbenches/flex-lab/lab12/README.md#github-pages).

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
pnpm.CMD run preview:web
pnpm.CMD run dev
pnpm.CMD run pack
```

`preview:web` serves the production web build from `dist/renderer` without starting Electron.

## GitHub Pages Demo

This repo is web-first: the React/Vite/Three.js app builds to static files under `dist/renderer`, while Electron is only the desktop shell.

The workflow in `.github/workflows/pages.yml` deploys the web demo on every push to `main`. To enable it after pushing:

1. Open the GitHub repository settings.
2. Go to `Pages`.
3. Set `Source` to `GitHub Actions`.
4. Re-run the `Deploy Web Demo` workflow if the first deployment has not started automatically.

For a private repository, GitHub Pages availability depends on the GitHub plan. For a public repository, the demo URL should be:

```text
https://sghy-ivd.github.io/flex-twin-studio/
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

## R08 实验室建模与材质交接

[R08 开发交接与复现步骤](docs/handoffs/FLEX_LAB_R08.md) · [逐项资产清单](workbenches/flex-lab/assets-r08.json) · [浏览器同机位对照](docs/handoffs/media/Flex_R07_R08_Comparison.jpg)
