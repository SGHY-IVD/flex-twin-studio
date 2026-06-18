# Coordinate And Asset Conventions

This document is the source of truth for FLEX Twin Studio coordinates and GLB authoring.

## Coordinate Layers

The project separates business coordinates from renderer coordinates.

- Business/world data uses millimeters.
- FLEX static configuration uses `device-mm`.
- Attached entities and anchors use `local-mm` relative transforms.
- `device-mm` is aligned to the official Opentrons FLEX deck/workspace frame for v0: D1 front-left-bottom is `(0, 0, 0)`.
- Three.js receives projected render coordinates only through the renderer adapter.
- GLB import transforms are asset adapters, not business data.

Do not write Three.js axis fixes into device state, action payloads, rules, or registry data.

The renderer projection keeps deck X and Y directions positive:

```text
three.x = device.x - viewportCenter.x
three.y = device.y - viewportCenter.y
three.z = device.z
```

Do not invert `device.y` in the renderer. Inverting Y moves official deck coordinates toward the visual front of the robot and puts deck/tool proxies outside the FLEX body.

## Official Opentrons Data

The FLEX geometry values are copied from the official Opentrons shared-data package.

Primary source files:

- `shared-data/deck/definitions/5/ot3_standard.json`
- `shared-data/deck/schemas/5.json`
- `shared-data/robot/definitions/1/ot3.json`
- `shared-data/robot/schemas/1.json`

Important official values:

- `ot3_standard.cornerOffsetFromOrigin = [-204.31, -76.59, 0]`
- `ot3_standard.dimensions = [854.995, 581.74, 0]`
- standard slot bounding box = `128 x 86 x 0 mm`
- cutout X step = `164 mm`
- cutout Y step = `107 mm`
- `ot3.mountOffsets.left = [-13.5, -60.5, 255.675]`
- `ot3.mountOffsets.right = [40.5, -60.5, 255.675]`
- `ot3.mountOffsets.gripper = [84.55, -12.75, 93.85]`

The robot schema defines `mountOffsets` as physical offsets from the center of the instrument carriage. They are not absolute tool positions.

## Deck Slots

Slot anchors store official slot origins, not visual centers.

Example:

- `slot:D1 = { x: 0, y: 0, z: 0 }`
- `slot:D2 = { x: 164, y: 0, z: 0 }`
- `slot:C1 = { x: 0, y: 107, z: 0 }`
- `slot:A3 = { x: 328, y: 321, z: 0 }`

Renderable interaction proxies add their own local bounds center:

- slot proxy center from slot origin = `{ x: 64, y: 43, z: 6 }`
- slot proxy size = `{ x: 128, y: 86, z: 3 }`

This lets placement logic use the real slot origin while the visible plate outline is centered over the slot.

Placed deck entities also keep their physical placement origin in `WorldState`.

- `entity.anchorId` points to the anchor that owns the placement point.
- `entity.transform.position` is the placed object's local offset from that anchor. For ordinary placement it is `{ x: 0, y: 0, z: 0 }`.
- For current primitive placeholders, that origin is the front-left-bottom corner.
- `entity.bounds.center` tells the renderer where the visible primitive center is relative to the origin.
- A `128 x 86 x 70 mm` module in `slot:D1` therefore stores `{ x: 0, y: 0, z: 0 }` in world state and renders at `{ x: 64, y: 43, z: 35 }`.

The absolute device coordinate is resolved on demand:

```text
slot:D1 local origin
  + module local offset
  = module device origin
```

For stacked entities:

```text
slot origin
  + module local offset
  + module stack-top anchor
  + labware local offset
  = labware device origin
```

Do not write this resolved absolute coordinate back into the attached child.

## Tool Mounts

Tool placement is hierarchical:

```text
device origin
  -> gantry Y pose
  -> carriage X pose
  -> official mount offset from carriage center
  -> tool GLB root
```

For the current static v0, we use a single initial carriage home pose:

```text
carriageHomePosition = { x: 477.2, y: 493.8, z: 253.475 }
```

Then:

```text
left mount    = carriageHomePosition + ot3.mountOffsets.left
right mount   = carriageHomePosition + ot3.mountOffsets.right
gripper mount = carriageHomePosition + ot3.mountOffsets.gripper
```

This produces:

- left mount `{ x: 463.7, y: 433.3, z: 509.15 }`
- right mount `{ x: 517.7, y: 433.3, z: 509.15 }`
- gripper mount `{ x: 561.75, y: 481.05, z: 347.325 }`

The `carriageHomePosition` constant is a digital-twin initialization pose. The mount offsets are official Opentrons shared-data values.

## Blender Export

Use standard Blender-to-glTF export. Do not bake project-specific coordinate fixes into the asset.

Recommended export policy:

- Keep Blender units in meters or model at real-world scale.
- Export GLB as standard glTF.
- It is acceptable to leave glTF as Y-up behavior because glTF import adapters handle it.
- Do not apply an extra manual mirror or rotation just to make the current renderer look right.
- Mesh children may be detailed and nested.
- Semantic root empties are required for parts that the app positions.

Current GLB adapter:

```text
rotation: X +90 degrees
scale: 1000
```

This converts the current Blender/glTF assets into render millimeters. If a future asset pipeline changes, update the asset definition transform instead of changing business coordinates.

## Asset Roots

Tool GLBs must have a semantic root empty at the physical installation point:

- `PIPETTE_SINGLE_CHANNEL`
- `PIPETTE_EIGHT_CHANNEL`
- `GRIPPER_FLEX`

The app places this root empty directly on the corresponding mount coordinate. Mesh children may be offset under that empty.

Robot/base GLB semantic nodes should follow the physical hierarchy:

```text
FLEX_BODY
  FLEX_BODY_MESH
  GANTRY_Y
    GANTRY_Y_MESH
    CARRIAGE_X
      CARRIAGE_X_MESH
      CARRIAGE_X_LEFT_MOUNT
      CARRIAGE_X_RIGHT_MOUNT
```

Future rigging should bind tools to these semantic nodes. The current v0 still loads the robot base as a single asset and uses official geometry data for interaction anchors.

Current asset audit:

- `GANTRY_Y` imports to `{ x: 477.2, y: 493.8, z: 253.475 }`.
- `CARRIAGE_X` imports to `{ x: 477.2, y: 493.8, z: 253.475 }`.
- `CARRIAGE_X_LEFT_MOUNT` imports to `{ x: 463.7, y: 433.3, z: 509.15 }`.
- `CARRIAGE_X_RIGHT_MOUNT` imports to `{ x: 517.7, y: 433.3, z: 509.15 }`.

These are already in the same official mm coordinate system after the GLB import adapter is applied.

## Mesh And Material Semantics
Machine-checkable asset naming and validation rules are defined in `docs/ASSET_AUTHORING_AND_VALIDATION.md`.


The material system contract is defined in `docs/MATERIAL_SYSTEM_CONTRACT.md`. This section gives the Blender/GLB authoring rules that support that contract.

The asset pipeline uses two parallel grouping systems.

Structural grouping uses objects, empties, collections, and mesh names. It answers "which physical part is this?"

Material grouping uses material slots and material names. It answers "what surface is this?"

These systems are intentionally independent:

- one mesh may contain several materials
- one material may appear on several meshes
- structure is used for transforms, animation, visibility, parent-child mounting, and high-level selection
- material semantics are used for visual replacement, PBR presets, texture swaps, and surface-level interaction regions

Recommended structural names:

```text
FLEX_BODY
  FLEX_BODY_MESH
  SCREEN_MESH
GANTRY_Y
  GANTRY_Y_MESH
CARRIAGE_X
  CARRIAGE_X_MESH
DECK_TILE_A1
  DECK_TILE_A1_MESH
```

Recommended visual material names:

```text
MAT_BODY_WHITE
MAT_BODY_BLACK_PLASTIC
MAT_RAIL_BRUSHED_METAL
MAT_RUBBER_BLACK
MAT_SCREEN_GLASS
MAT_LED_DIFFUSER
MAT_CLEAR_PLASTIC
```

Recommended interaction/state material names:

```text
MAT_INTERACTIVE_SCREEN
MAT_INTERACTIVE_BUTTON
MAT_INTERACTIVE_HANDLE
MAT_INTERACTIVE_LATCH
MAT_INTERACTIVE_GRIP_PAD
MAT_INTERACTIVE_PLACEMENT_ZONE
MAT_STATE_LED
MAT_STATE_SCREEN_CONTENT
MAT_STATE_WARNING_LIGHT
```

Use material slots to mark actual clickable surface regions when the real-world affordance is a surface instead of a whole part. Examples:

- screen glass on the robot body
- a latch face on a module
- a button cap
- an LED diffuser
- a gripper jaw pad
- a labeled touch zone

The renderer may report a hit as:

```text
entity id + mesh name + material name + inferred region role + hit point
```

Business rules still decide what the click means. A material name can identify "this is a screen surface", but it must not encode whether opening the screen is legal in the current device state.

Keep these names stable across asset revisions. Colors, textures, roughness, and normal maps may change freely behind the same material name. If a semantic material slot is renamed, update the device material catalog and material tests in the same change.

## Hard Rules

- Do not derive deck spacing with row/column gaps.
- Do not treat `mountOffsets` as absolute world positions.
- Do not mirror Y in renderer projection.
- Do not put renderer centering offsets into `WorldState`.
- Do not store primitive visual centers as deck placement origins.
- Do not store resolved child world coordinates as attached entity local coordinates.
- Do not edit Three.js parent-child relationships from feature code.
- Do not attach assets by mesh name when an explicit business anchor is required.
- Do not modify GLB geometry to compensate for app coordinate bugs.
- Do not encode business legality in material names. Material names may identify surface roles only.
- Do not rename semantic material slots casually. Code may map them to interaction roles and PBR presets.
- Add or update tests when changing official geometry constants.

