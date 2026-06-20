# Asset Anchor Contract

This document defines how FLEX Twin Studio uses asset anchors as the spatial interface between official data, business actions, and renderer assets.

## Principle

Anchors are semantic API points. Mesh is visual representation.

```text
official shared-data -> generated anchors -> semantic actions -> device-mm targets
visual mesh / texture / LOD -> renderer appearance only
```

Do not infer protocol behavior from mesh vertices. Do not fix action coordinates by moving visual mesh away from its semantic root.

## Sources

Anchor provenance must be explicit.

| Source | Meaning | Examples |
| --- | --- | --- |
| `official-shared-data` | Directly read from or strictly derived from Opentrons JSON | labware wells, dimensions, stack offsets, grip height |
| `official-analysis` | Derived from structured protocol analysis command data | protocol labware IDs, location sequences, labware offsets |
| `project-defined` | Project-authored semantic surface or mechanism point absent upstream | screen region, button, module lid hinge, gripper jaw visual pivot |
| `official-derived-helper` | Project helper generated from official fields plus a documented project semantic | gripper local Y-face anchors from official dimensions and `gripHeightFromLabwareBottom` |
| `generated-helper` | Build-time helper derived from other anchors for authoring or inspection | bounds center, top center, slot origin from `cornerOffsetFromSlot` |

Generated `.blend` files should store source information in `fdt_*` extras where practical. Generated GLB anchor catalogs should preserve those extras.

## Required Anchor Groups

### Labware / Tip Rack / Lid

```text
ROOT
└── HELPERS
    ├── FRAME_ANCHORS
    ├── WELL_ANCHORS
    ├── STACK_ANCHORS
    └── GRIPPER_ANCHORS
```

`FRAME_ANCHORS` should include:

- `LABWARE_ORIGIN_ANCHOR`
- `SLOT_ORIGIN_ANCHOR` derived as `-cornerOffsetFromSlot`
- `FOOTPRINT_CENTER_ANCHOR`
- `BOUNDS_CENTER_ANCHOR`
- `BOTTOM_CENTER_ANCHOR`
- `TOP_CENTER_ANCHOR`
- `BOUNDS_MIN_ANCHOR`
- `BOUNDS_MAX_ANCHOR`

`WELL_ANCHORS` should include for each generated well:

- `WELL_A1_ANCHOR` for official well bottom `x/y/z`
- `WELL_A1_CENTER_ANCHOR` for `z + depth / 2`
- `WELL_A1_TOP_ANCHOR` for `z + depth`

`STACK_ANCHORS` should include top placement helpers and official stacking offset anchors when present.

`GRIPPER_ANCHORS` should include grip compatibility metadata and grip pose anchors when official grip data exists. When `gripHeightFromLabwareBottom` exists and the labware is gripper-compatible, generated labware assets expose `GRIP_CENTER_ANCHOR`, `GRIP_NEG_Y_FACE_ANCHOR`, and `GRIP_POS_Y_FACE_ANCHOR`. The Y-face anchors are official-derived helpers: X is the labware long-axis center, Y is the local negative/positive short-axis face, and Z is the official grip height. Legacy `GRIP_NEG_X_FACE_ANCHOR` and `GRIP_POS_X_FACE_ANCHOR` are invalid for FLEX labware assets.

### Adapter

Adapters should follow the labware groups when they are represented by official labware definitions with `allowedRoles: ["adapter"]`.

Future dedicated adapter generators may add:

```text
PARENT_INTERFACE_ANCHORS
CHILD_PLACEMENT_ANCHORS
```

Those anchors must still resolve to official `cornerOffsetFromSlot`, stack offsets, module addressable areas, or project-owned adapter mechanism data.

### Deck / Fixture

Deck and fixture assets should expose:

```text
CUTOUT_ANCHORS
ADDRESSABLE_AREA_ANCHORS
MODULE_PLACEMENT_ANCHORS
STAGING_OR_TRASH_ANCHORS
TILE_REPLACEMENT_ANCHORS
```

Official FLEX cutouts, fixtures, and addressable areas come from `shared-data/deck/definitions/5/ot3_standard.json`.

### Module

Module assets should expose:

```text
FRAME_ANCHORS
DECK_INTERFACE_ANCHORS
LABWARE_PLACEMENT_ANCHORS
MOVING_PART_ANCHORS
LID_ANCHORS
STATE_DISPLAY_ANCHORS
```

Official dimensions, compatible areas, and module-to-labware relationships should stay in the FLEX device package. Project-defined mechanism anchors such as lid hinges or screen/status areas should be documented as project-owned.

### Tools

Tool assets should expose:

```text
MOUNT_ANCHORS
NOZZLE_ANCHORS
TIP_SOCKET_ANCHORS
GRIPPER_TCP_ANCHORS
JAW_ANCHORS
```

Pipette/gripper installation roots are placed by official robot mount offsets. Nozzle and gripper TCP anchors are the interface for semantic motion and may be project-owned when official data does not define detailed local tool geometry.

## Anchor Catalog

The anchor catalog is a generated build artifact conforming to `schemas/asset-anchor-catalog.schema.json`.

It may be created by:

- reading `fdt_position_mm` from GLB node extras
- reading GLB node transforms only for legacy assets without semantic extras
- direct generator output when a template generator already has official coordinates

Runtime action systems should prefer the catalog or device package anchor registry over traversing renderer objects. GLB anchors remain valuable for visual inspection, asset validation, and renderer binding, but Three.js loading should not be required before business logic can resolve an anchor.

Generate and validate catalogs with:

```powershell
pnpm.CMD run assets:anchors:models
pnpm.CMD run assets:anchors:audit
```

Catalog entries preserve root `fdt_*` metadata, anchor group metadata, explicit source coordinates, summary counts, and migration warnings. This makes the GLB a checkable semantic projection of official JSON rather than an opaque visual file.

## Motion Rule

Motion targets should use semantic anchors:

```text
entityId + anchorId + optional offset
```

Examples:

```text
labware:plate-1 -> well:A1:bottom -> offset z +1
tiprack:tips-1 -> well:H12:top
labware:plate-1 -> gripper:grip-center
deck:B2 -> placement:origin
```

Coordinates are produced after anchor resolution in business `device-mm`, then renderer adapters convert them into engine transforms.

Official analysis coordinates are allowed for coordinate commands, validation, and fallback only.

## Validation Expectations

Asset validation should detect:

- missing required anchor groups for generated official assets
- anchors without `fdt_position_mm` when the source should be official data
- unknown or unstable anchor names in semantic device assets
- GLB node transforms that exist but lack explicit source metadata
- duplicate anchor IDs inside one asset

Do not hide a missing expected anchor behind runtime fallback geometry. Missing semantic anchors are asset-pipeline errors.
