# Scene Authoring Pipeline

This document reserves the future workflow for authoring rooms, cameras, lighting, and non-device presentation scenes with visual tools.

The current product focus remains the FLEX device itself. These contracts are intentionally unused by the runtime until we start building room, avatar, or immersive scene features.

## Intent

Visual editors should author what is easier to see than to imagine in code:

- room layout
- camera composition
- light rigs
- static furniture and environment props
- device placement markers
- screen interaction markers
- avatar spawn or navigation reference points

Business logic still belongs to the kernel:

- device entities
- deck slots and mounts
- labware, adapters, modules, and tools
- placement legality
- attachments and transform resolution
- actions and protocol-derived state

## Recommended Workflow

```text
Blender / Three.js Editor / Spline
  -> export GLB or scene parameters
  -> normalize semantic node names
  -> register a ScenePreset
  -> mount device worlds onto scene markers
  -> render through the current renderer adapter
```

The editor is a creation tool, not the source of device truth.

## Scene Preset Contract

Reserved TypeScript contract:

- `ScenePreset`
- `SceneAssetReference`
- `SceneMarker`
- `SceneCameraPreset`
- `SceneLightPreset`

Source file:

- `src/kernel/contracts/scene.ts`

Scene presets should stay renderer-neutral. A Three.js implementation may consume them, but the data must not expose raw Three.js classes.

## Semantic Node Names

Use uppercase semantic empty nodes for objects the app may reference.

Suggested names:

```text
ROOM_ROOT
FLEX_PLACEMENT_PRIMARY
FLEX_PLACEMENT_SECONDARY
CAMERA_OVERVIEW
CAMERA_SCREEN_CLOSEUP
CAMERA_DECK_CLOSEUP
LIGHT_KEY
LIGHT_FILL
LIGHT_RIM
SCREEN_INTERACTION_ZONE
AVATAR_SPAWN_PRIMARY
NAV_POINT_<NAME>
ANNOTATION_<NAME>
```

Decorative meshes do not need semantic names unless the app must reference them.

## Marker Rules

- A marker is a coordinate reference, not a mesh.
- A marker should be an empty/null object in the authoring tool.
- Marker transforms are local to the scene root.
- Device worlds mount to `device-placement` markers.
- Screen and avatar interactions may use dedicated markers later.
- Marker names are stable API. Renaming a marker is a breaking scene change.

## Units And Axes

Scene presets declare their source unit:

- `m` for standard glTF/Blender-style scene assets
- `mm` for already-normalized engineering scenes

Runtime adapters convert scene assets into renderer units. Do not bake one-off project offsets into exported meshes to compensate for application bugs.

## Boundary

Allowed in scene authoring:

- static room geometry
- decorative props
- authored camera positions
- authored light positions
- visual reference markers

Not allowed in scene authoring:

- deck slot coordinates
- labware stack state
- module placement state
- pipette or gripper ownership
- protocol progress
- action queue state

Those facts belong to `WorldState`, device packages, and the action system.

## Future Runtime Hook

When this becomes active, the app should add a scene layer that can:

1. load a `ScenePreset`
2. load its static scene GLB
3. create render-only environment entities
4. expose markers as attachment anchors for device roots
5. mount a device `WorldState` under a selected marker
6. keep device business state independent from room presentation state

Until then, this document and contract are placeholders to keep the direction explicit.
