# Camera System Contract

This document defines the FLEX Twin Studio camera system. The camera is a presentation system, not a device simulation system. It reads world state, render-tree anchors, interaction state, and action cues, then produces view frames for a renderer adapter.

## Core Principle

The camera must protect the illusion of physical presence.

FLEX should feel like a real device on a bench, not a free-floating paper model. Default product views are guided, constrained, damped, and front-elevated. Debug free camera is allowed only as a development tool.

```text
WorldState / RenderTree / Anchors
        -> CameraTargetResolver
        -> VirtualCamera presets
        -> CameraDirector / CameraBrain
        -> CameraRigAdapter
        -> Three.js, PlayCanvas, or another renderer camera
```

The camera system never mutates `WorldState`. It may subscribe to interaction and action events, but it only outputs presentation frames.

## Engine Boundary

Camera core is engine-agnostic.

Allowed in camera core:

- project `Vector3` values in millimeters
- camera intents, targets, presets, constraints, blends, and priority rules
- pure math for framing and interpolation
- manual override state

Forbidden in camera core:

- `THREE.Vector3`
- `PerspectiveCamera`
- `OrbitControls`
- WebGL, canvas, DOM, renderer objects
- direct mutation of render assets or world entities

Renderer-specific code belongs in an adapter such as `ThreeCameraRigAdapter`.

## Mature Pattern

The design follows mature game-engine camera systems such as Unity Cinemachine and Unreal Camera Manager/Sequencer:

```text
many virtual camera intentions
  -> priority and state policy
  -> blend / cut / follow behavior
  -> one final camera frame
  -> renderer adapter applies it
```

Business systems do not set camera position directly. They emit camera intents or cues.

## Guided Camera

Default product mode is guided camera, not free camera.

Guided camera allows user control inside a protected envelope:

- orbit target stays near the device, selected entity, or current action target
- minimum distance prevents entering a one-sided shell or clipping into assets
- maximum distance prevents the device feeling like a toy model
- polar/elevation limits prevent underside and extreme rear views
- damping and small inertia give the device a sense of weight
- automatic focus uses blends instead of abrupt teleports unless a cut is requested
- closeups preserve enough context to understand the deck, slot, or parent object

Debug free camera may disable those limits, but it must be clearly separate from product mode.

## FLEX Operator View

The default FLEX product camera uses the onboard touchscreen as the operator-height reference, then frames the deck from a constrained front-elevated viewpoint.

The intended physical viewpoint is:

```text
operator stands in front of the screen
camera eye is near or slightly above screen top height
view direction slopes downward toward the deck workspace
screen and front shell remain spatial references
workspace, labware, modules, tools, and gantry are the visual priority
```

This is neither a pure top-down engineering view nor a free model orbit. It is a real operator view.

## Targets

Camera targets describe what should be looked at, not where the camera must stand.

Supported target kinds:

- world point in device millimeters
- entity center or bounds
- entity anchor such as `TOP_CENTER_ANCHOR`, `WELL_A1_TOP_ANCHOR`, `GRIP_CENTER_ANCHOR`
- selection target from interaction state
- active action target from an action sequence cue
- device reference target such as deck center or screen center

Assets should provide semantic view targets only when the target is meaningful. Do not add camera position anchors to every labware file. Labware already exposes enough target anchors through frame, well, stack, and gripper anchors.

Optional asset group for special device/product views:

```text
HELPERS
  VIEW_TARGET_ANCHORS
    SCREEN_CENTER_ANCHOR
    SCREEN_TOP_ANCHOR
    DECK_WORKSPACE_CENTER_ANCHOR
    OPERATOR_VIEW_REFERENCE_ANCHOR
```

These are view targets, not camera positions.

## Virtual Camera Presets

Virtual camera presets define how to frame a target.

Initial preset ids:

| Preset | Purpose |
| --- | --- |
| `operator-overview` | Default front-elevated operator view, deck-centered and screen-height aware. |
| `deck-configuration` | More readable configuration view for slots, modules, adapters, and labware stacks. |
| `inspect-labware` | Push toward a selected labware while preserving its slot context. |
| `inspect-well` | Close view around a well or well group; still constrained to avoid paper-model clipping. |
| `inspect-module` | Module-focused view that sees top state and some side volume. |
| `follow-tool` | Medium follow shot for pipette or gripper movement. |
| `gripper-closeup` | Close but contextual view for gripper pickup/drop moments. |
| `screen-focus` | Camera target is the device touchscreen, like an operator leaning in. |
| `cinematic-action` | Higher-priority action cue for guided protocol presentation. |
| `debug-free` | Development-only unrestricted view. |

Presets define target strategy, distance strategy, elevation, azimuth, field of view, constraints, feel, and blend defaults. They do not contain renderer objects.

## Priority

When multiple camera intents compete, CameraDirector chooses the winner.

Default priority order:

```text
manual override
  > modal focus
  > cinematic action
  > active action follow
  > selection inspect
  > setup/configuration view
  > idle overview
```

Manual user control should never feel like the system is fighting the mouse. When a manual override is active, lower-priority automatic intents are ignored or deferred until the override expires.

## Motion Feel

Camera motion should feel weighted but responsive.

Recommended default feel:

- moderate damping for user orbit
- low inertia, enough to feel mass but not drift
- `easeInOutCubic` for focus transitions
- spring/damped follow for moving tools
- dead zone or soft zone for tiny target movement
- explicit cut only for debug, modal reset, or highly intentional cinematic edits

## Constraints

Camera constraints protect composition and physical plausibility.

Common constraints:

- `minDistanceMm`
- `maxDistanceMm`
- `minElevationDeg`
- `maxElevationDeg`
- `azimuthDeg` or constrained azimuth range
- `targetBoundsPaddingMm`
- `preventInsideModel`
- `allowUndersideView`
- `manualOrbitAllowed`
- `manualPanAllowed`
- `manualZoomAllowed`

Product presets should default to `preventInsideModel: true` and `allowUndersideView: false`.

## Action Integration

Action systems may emit camera cues, but they do not control renderer cameras.

Example semantic cue:

```ts
{
  kind: 'camera-intent',
  source: 'action-cue',
  presetId: 'follow-tool',
  target: { kind: 'entity-anchor', entityId: 'pipette-left', anchorId: 'NOZZLE_A1_ANCHOR' },
  priority: 'active-action-follow'
}
```

The director may accept, blend, defer, or ignore that cue depending on manual override and higher-priority camera state.

## Renderer Adapter

Renderer adapters apply engine-agnostic camera frames.

Adapter responsibilities:

- convert project millimeter coordinates into renderer coordinates
- apply camera position, target, fov, near, and far
- map constraints to controls if the engine has controls
- report manual user control events back to CameraDirector
- expose debug view state without leaking renderer types into camera core

Three.js implementation will likely use `PerspectiveCamera` and constrained orbit behavior, but those details stay in `runtime/three`.

## Validation

Camera core should be tested with pure code:

- preset defaults match product intent
- default operator view is front-biased and elevated
- deck configuration view is more top-readable than operator overview
- debug-free allows underside and disables product clipping protections
- manual override wins over selection/action intents
- generated frames use finite numbers and honor distance/elevation constraints
- camera core has no imports from renderer packages

Renderer adapters can have separate integration tests and visual smoke checks.
