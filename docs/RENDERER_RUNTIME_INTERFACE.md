# Renderer Runtime Interface

This document reserves the renderer package interface for future backend swaps.

The current backend is Three.js. We are not splitting directories yet. The immediate goal is to keep `src/runtime/three` aligned with the same contract a future PlayCanvas, Babylon, or WebGPU backend would implement.

## Contract Location

The TypeScript reservation lives in:

- `src/kernel/contracts/rendererRuntime.ts`

The contract exports:

- `RendererPackageManifest`
- `RendererCapabilities`
- `RendererMountOptions`
- `RendererRuntimeError`
- `RendererPickPoint`
- `RendererViewState`
- `RendererRuntime`
- `RendererPackageFactory`

## Required Runtime Shape

```ts
interface RendererRuntime {
  readonly manifest: RendererPackageManifest

  mount(options: RendererMountOptions): void
  applySnapshot(snapshot: RenderSnapshot): void
  applyPresentation(plan: PresentationPlan): void
  pick(point: RendererPickPoint): InspectableTargetInfo | null
  setViewState?(viewState: RendererViewState): void
  getViewState?(): RendererViewState
  resize?(): void
  dispose(): void
}
```

## Input Contracts

Renderer runtimes consume:

- `RenderSnapshot`
- `PresentationPlan`
- engine-agnostic camera frames from `SemanticCameraDirector`
- optional view state
- optional manual camera override state
- pointer/pick coordinates

Renderer runtimes emit:

- inspectable hover/select targets
- recoverable or fatal runtime errors
- optional view state
- optional manual camera override state

Renderer runtimes do not consume:

- `WorldState` directly
- Opentrons analysis commands
- device placement rules
- React component state
- action handlers

## Capabilities

Each backend must report capability flags.

Examples:

- `pbrMaterials`
- `shadows`
- `environmentLighting`
- `gltfAssets`
- `gltfAnimations`
- `instancing`
- `postprocessing`
- `outlineHighlight`
- `materialPicking`
- `offscreenThumbnails`

Feature code must ask for capabilities instead of checking for a specific engine name.

Correct:

```text
if renderer.capabilities.gltfAnimations then request clip playback
```

Incorrect:

```text
if renderer is Three.js then play gripper clip
```

## Snapshot Reconciliation

`applySnapshot` reconciles the complete logical render tree.

It may:

- create engine objects
- load or unload assets
- update transforms
- apply materials
- update engine parent-child links
- create or remove interaction proxies
- render explicit primitives and asset-error markers

It must not:

- write back into `WorldState`
- create hidden business entities
- infer device rules from mesh names
- keep stale children when a parent disappears from the snapshot

## Presentation Playback

## Camera Application

Renderer camera code is an adapter for kernel camera frames.

It may:

- convert `device-mm` camera frames into engine coordinates
- apply position, target, FOV, near, and far values
- map camera constraints to renderer controls
- report user orbit, pan, zoom, or debug-free state as manual override state

It must not:

- choose business targets by reading Opentrons or FLEX data directly
- let `OrbitControls` or another engine control become the source of camera truth
- leak `PerspectiveCamera`, `THREE.Vector3`, DOM, or canvas types into `src/kernel/camera`
