# Asset Authoring And Validation

This document defines the asset rules that can be checked by tools. A GLB should fail validation before it can silently break placement, picking, material styling, or future animation binding.
The schema-driven data strategy is defined in `docs/SCHEMA_DRIVEN_STRATEGY.md`. Future asset manifests should conform to `schemas/asset-manifest.schema.json`.
The end-to-end asset build boundary is defined in `docs/ASSET_PIPELINE_CONTRACT.md`.

## Authoring Model

Authors edit `.blend` source files. GLB files and generated catalog or manifest data are build outputs.

Treat `.blend` files as source data, similar to database records. A generator may create a missing file, but existing `.blend` files should be migrated non-destructively, not regenerated over the top of authored mesh. In this model, `EXPORT` meshes and material assignments are protected authored data; generated `HELPERS` anchors are rebuildable semantic indexes.

For generated official-data assets, the preferred workflow is:

```text
official shared-data
  -> Blender template generator
  -> .blend source
  -> Blender CLI export
  -> .glb
  -> GLB inspection
  -> generated catalog / manifest
  -> asset and schema validation
```

Do not hand-write a manifest to compensate for a misnamed GLB node or material. Fix the `.blend` source or the generator, then rebuild and inspect the GLB.

Expected missing artwork should be represented by generated placeholder `.blend` and `.glb` files sized from official data. Runtime fallback exists only for unexpected load or renderer failures.

## Labware Template Pipeline

Official labware templates are generated from the synced Opentrons definition JSON files. This keeps footprint, dimensions, load names, and well anchors aligned with official shared-data while leaving mesh quality as an authoring task.

Generate a single editable `.blend` source:

```powershell
pnpm.CMD run labware:template -- --load-name opentrons_flex_96_tiprack_200ul
```

The command refuses to overwrite an existing `.blend` unless `--force` is supplied. Use `--force` only for disposable generated samples. Hand-authored assets should be migrated.

Export a generated or hand-refined `.blend` source to GLB:

```powershell
pnpm.CMD run assets:export:glb -- --blend assets/source/blender/labware/opentrons_flex_96_tiprack_200ul.blend --out assets/models/labware/opentrons_flex_96_tiprack_200ul.glb
```

Migrate generated anchor data in existing `.blend` sources without touching `EXPORT` meshes:

```powershell
pnpm.CMD run labware:anchors:migrate -- --only opentrons_flex_96_tiprack_200ul
```

Use migration when official data, anchor schema, or project semantic rules change after a `.blend` exists. The migration command rebuilds managed `HELPERS` groups and verifies `EXPORT` mesh fingerprints before saving. Re-generation with `--force` is only for disposable generated samples.

The generator creates a semantic root empty, a dimension reference or draft mesh, official-data semantic anchor empties, optional well reference markers, and archetype-defined `MAT_` material slots. Authors may replace the placeholder mesh with a refined model, but should preserve the root, anchor names, and material semantics unless matching manifests and tests are updated in the same change.

Generated labware anchor groups are not hand-authored visual geometry. They are a machine-readable projection of official Opentrons JSON fields:

```text
ROOT
├── EXPORT
│   └── *_BODY_MESH
├── HELPERS
│   ├── FRAME_ANCHORS
│   ├── WELL_ANCHORS
│   ├── STACK_ANCHORS
│   └── GRIPPER_ANCHORS
└── INTERACTION
```

`FRAME_ANCHORS` contains bounds and placement frame points derived from official dimensions and `cornerOffsetFromSlot`. `SLOT_ORIGIN_ANCHOR` is a derived helper at `-cornerOffsetFromSlot`, which lets tooling see where the parent slot origin lies relative to the labware origin.

`WELL_ANCHORS` contains one bottom, center, and top anchor for each generated well. These are derived from official `wells[*].x/y/z/depth`. The bottom anchor keeps the historical `WELL_A1_ANCHOR` style name; the additional points use `WELL_A1_CENTER_ANCHOR` and `WELL_A1_TOP_ANCHOR`.

`STACK_ANCHORS` contains top-origin/top-center helpers from official dimensions and transform-vector anchors for official `stackingOffsetWithLabware` and `stackingOffsetWithModule` entries. These are placement vectors for business logic, not extra physical mesh.

`GRIPPER_ANCHORS` contains gripper compatibility metadata and, when the official definition provides `gripHeightFromLabwareBottom`, derived grip center and local Y-face anchors. Official `gripperOffsets` are exported either as full pickup/drop pose anchors when a grip height exists or as offset-vector anchors when the definition only provides offsets. Definitions with `parameters.quirks` containing `gripperIncompatible` are marked incompatible and do not receive grip pose anchors.

Each generated anchor stores `fdt_position_mm` in official labware-local millimeters. The glTF node transform may be axis-converted by Blender export; consumers that need official coordinates should prefer the explicit `fdt_*` metadata over raw GLB translation values.

Material slots come from `assets/material-archetypes/flex-material-archetypes.json`. You may leave slots unused. Do not add new Blender materials unless the slot is first added to the archetype catalog and tests.

## Official Versions And Visual Versions

Opentrons labware definitions may have multiple official versions. Those versions are physical data versions, not automatically separate 3D models.

For labware templates:

- `fdt_official_definition_key` records the official `namespace/loadName/version` used to seed the template.
- `fdt_visual_model_key` defaults to `loadName`.
- `fdt_visual_model_version` is project-owned and changes only when the visual asset itself needs a new model revision.
- multiple official versions can reuse the same `.blend` and GLB when the visible object has not changed.

If official dimensions or well guides change, migration tools should update metadata and authoring guides or report the difference. They should not overwrite authored mesh unless an explicit destructive migration is reviewed.

The scripts use `BLENDER_EXE` when set, otherwise they try `D:\建模软件\blender\blender.exe`.

## Profiles

The repo uses two audit profiles.

| Profile | Applies To | Goal |
| --- | --- | --- |
| Semantic device assets | `assets/models/robots`, `assets/models/tools`, `assets/models/deck`, and assets with `rootNodeName` | Strict structure, root, mesh, and material naming. |
| Generated labware assets | `assets/models/labware` | GLB health, registration, path, and fallback checks. |

New hand-authored assets should use the semantic device profile unless they are produced by a documented generator.

## File Names

Use lower snake case for authored GLB files.

Good:

```text
assets/models/robots/flex_robot_base.glb
assets/models/tools/flex_pipette_single.glb
assets/models/deck/flex_deck_tile_col_1.glb
```

Generated labware file names may include official load-name dots such as `6.9ml`, but they must be lowercase ASCII and must not contain spaces.

Do not use `final`, `new`, `copy`, dates, or version notes in filenames. Versioning belongs in source control and manifests.

## Semantic Roots

Every semantic device asset must have one registered semantic root.

- The root name must match `AssetDefinition.rootNodeName`.
- The root name must be uppercase snake case.
- The root is an empty/group node at the physical installation origin.
- The root node must not directly contain mesh geometry.
- Mesh nodes and child anchor empties live under the root.

Examples:

```text
FLEX_BODY
PIPETTE_SINGLE_CHANNEL
PIPETTE_EIGHT_CHANNEL
GRIPPER_FLEX
FLEX_DECK_TILE_COL_1
```

## Mesh Nodes

Mesh object nodes should describe physical structure and end with `_MESH`.

Good:

```text
FLEX_BODY_MESH
GANTRY_Y_MESH
CARRIAGE_X_MESH
SCREEN_MESH
PIPETTE_SINGLE_CHANNEL_MESH
```

Child empties that represent mount points or animation pivots are semantic nodes, not mesh nodes:

```text
GANTRY_Y
CARRIAGE_X
CARRIAGE_X_LEFT_MOUNT
CARRIAGE_X_RIGHT_MOUNT
```

Avoid Blender leftovers such as `Cube`, `Cube.001`, or `FLEX_BODY_MESH.002` in semantic device assets.

## Material Names

Material names are stable semantic surface handles. They are not final colors and they are not runtime state.

Common archetypes reserve slots for:

- labware bodies, skirts, rims, labels, wells, liquid visibility, and well/debug anchors
- tip rack tops, black bases, tip colors, filters, and tip positions
- adapters, alignment marks, placement surfaces, and metal inserts
- lids, clear/frosted plastic, labels, and handles
- modules, top plates, deck interfaces, heated/magnetic/shaker surfaces, lids, screens, buttons, and LEDs
- deck fixtures, rails, staging areas, trash, placement zones, and handles
- robot body paint, rails, rubber feet, screen glass, LEDs, and screen/button interaction surfaces
- pipette bodies, nozzles, shafts, ejectors, mount interfaces, and nozzle debug markers
- gripper body, jaws, grip pads, sensors, and jaw-center debug markers

Authored semantic materials should use uppercase `MAT_` names:

```text
MAT_BODY_WHITE
MAT_BODY_BLACK_PLASTIC
MAT_RAIL_BRUSHED_METAL
MAT_RUBBER_BLACK
MAT_SCREEN_GLASS
MAT_LED_DIFFUSER
MAT_CLEAR_PLASTIC
MAT_INTERACTIVE_SCREEN
MAT_INTERACTIVE_BUTTON_START
MAT_INTERACTIVE_HANDLE
MAT_INTERACTIVE_LATCH
MAT_INTERACTIVE_GRIP_PAD
MAT_INTERACTIVE_PLACEMENT_ZONE
MAT_STATE_LED
MAT_STATE_SCREEN_CONTENT
```

Do not use default or language-specific material names such as `Material.001`, `??.001`, `Car Paint`, `???`, or `???`.

Do not encode legality or transient state in material names. Use `MaterialOverride`, interaction policy, or rules instead.

## Interaction Surfaces

Use material slots to mark real clickable surfaces when the affordance is a surface rather than a whole physical part.

- `MAT_INTERACTIVE_SCREEN` for a virtual device screen region
- `MAT_INTERACTIVE_BUTTON_*` for button caps or command areas
- `MAT_INTERACTIVE_HANDLE` for handles
- `MAT_INTERACTIVE_LATCH` for latches
- `MAT_STATE_LED` for state indicators
- `MAT_STATE_SCREEN_CONTENT` for screen content surfaces

Material names produce semantic hints only. Interaction policy still decides whether a click is legal in the current mode.

## Validation Commands

Run the default audit during normal development:

```powershell
pnpm.CMD run assets:audit
```

The default audit fails on structural problems that can break loading:

- registered GLB file is missing
- GLB cannot be parsed
- registered `rootNodeName` is missing from the GLB
- semantic device asset is missing a `rootNodeName`

Run strict audit before accepting hand-authored semantic assets:

```powershell
pnpm.CMD run assets:audit:strict
```

Strict audit additionally rejects semantic asset hygiene problems:

- unnamed nodes, meshes, or materials
- Blender suffixes such as `.001`
- mesh object nodes that do not end in `_MESH`
- semantic roots that contain geometry directly
- material names that do not follow the `MAT_...` scheme
- unregistered GLB files under `assets/models`

The audit script is `tools/audit-assets.mjs`.

Generate the semantic anchor catalog for model assets:

```powershell
pnpm.CMD run assets:anchors:models
```

Validate anchor catalog semantics directly from GLB files:

```powershell
pnpm.CMD run assets:anchors:audit
```

The anchor audit checks generated official-data assets for required anchor groups, explicit `fdt_position_mm` coordinates, duplicate anchor IDs, and required frame/well anchors such as `SLOT_ORIGIN_ANCHOR` and `WELL_A1_ANCHOR`. During migration, legacy labware without semantic anchors is reported as a warning in default mode and as an error in strict mode.

## Current Migration Note

Some existing FLEX assets still contain historical Blender material names such as `Car Paint`, `???`, or `??.001`. These are tolerated by the default audit so the app remains usable during migration. They are intentionally reported by strict audit and should be renamed as the assets are re-authored.

当前甲板、A1 盖板与两款模块的装配验收从仓库根目录运行 `npm run assets:verify:stage`。该命令同时检查正式输出、应用入口和已登记的坐标。见 [阶段验收](../workbenches/flex-lab/lab12/acceptance/README.md)。
