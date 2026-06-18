# Renderer Contract

Renderers consume `RenderSnapshot`.

They do not consume:

- protocol commands
- device package rules
- action handlers
- raw business state mutations

## Current Backend

The current backend is Three.js:

- `ThreeSceneRuntime` owns scene, camera, lights, pointer controls, picking, and render loop.
- `RenderEcsThreeAdapter` reconciles `RenderSnapshot` into Three objects.

The future runtime interface is reserved in:

- `src/kernel/contracts/rendererRuntime.ts`
- `docs/RENDERER_RUNTIME_INTERFACE.md`

Current Three.js code is not required to move directories yet. It should gradually conform to the same runtime lifecycle:

```text
mount -> applySnapshot -> applyPresentation -> pick -> dispose
```

## Future Backends

PlayCanvas, Babylon, Unity WebGL, or a lightweight canvas renderer should be able to implement the same contract.

## Asset Policy

`assetKey` is a request. The projection layer resolves that request before a renderer sees it.

Renderers may:

- report capabilities through `RendererCapabilities`
- load GLB for `asset` renderables
- render explicit primitive renderables such as interaction proxies
- render `asset-error` renderables as obvious runtime errors
- use low-poly LOD for registered assets
- skip optional visual enhancements

Missing assets must not crash the app, but they must not appear as normal geometry. Known missing artwork should be generated as placeholder GLB during the asset pipeline. Unexpected missing registrations, missing URIs, loader failures, or missing root nodes must surface as explicit asset-error state.

Renderer adapters may convert official device millimeters into renderer coordinates. These projection offsets and axis conversions must stay inside renderer or asset adapter code; they must not be written back into `WorldState`.

## Materials And Style

Renderers consume renderer-neutral material intent.

- `RenderEntity.material` is a lightweight fallback for explicit primitives, interaction proxies, and asset-error markers.
- GLB asset materials should preserve their original material names for picking and catalog resolution.
- Device packages may bind asset material names to `MaterialToken` ids, but renderer packages convert `MaterialAppearance` into actual engine materials.
- HDR, tone mapping, shadows, physical material choices, texture loading, and unsupported-field fallback are renderer implementation details.
- Material overrides for hover, selection, LEDs, screens, calibration, or themes must not mutate `WorldState`.
- Renderer adapters must not use material names to decide action legality.

The material boundary is defined in `docs/MATERIAL_SYSTEM_CONTRACT.md`.

## Parent-Child Projection

Render parent-child relationships are generated from business ECS attachment state.

- Attached entities derive their render parent from `entity.anchorId -> anchor.ownerId`.
- Anchor proxies render under their owner entity.
- Root entities render under the renderer scene root.
- Primitive visual centers are represented by `RenderEntity.visualOffset`; asset roots are not shifted by primitive bounds.
- Projection may receive an entity visibility predicate from interaction policy.
- If an entity is hidden, render descendants attached to that entity are hidden too.
- A render entity with `parentId` must reference another entity in the same `RenderSnapshot`; hidden parents must not make children float under the scene root.

Renderer adapters may call their engine parenting APIs only while reconciling a `RenderSnapshot`. Application features, actions, rule handlers, protocol importers, and HUD code must not call engine parenting APIs directly.

## Interaction Proxies

Anchor interaction proxies are optional render entities produced during world-to-render projection.

- Projection may omit proxies by mode or policy.
- Renderer adapters do not decide whether a deck slot, hardware mount, or stack-top is currently editable.
- Visible proxies may be selectable if the projection marks them selectable.
- Hidden proxies are not represented in `RenderSnapshot`, so every renderer backend gets the same interaction surface.

## Mode-Based Visibility

The renderer does not know configuration modes. The application may pass policy predicates into projection:

- `shouldShowEntity(entityId, world)`
- `shouldShowAnchorProxy(anchorId, world)`

These predicates are pure filters. They never mutate `WorldState`.

For static configuration 1.0, hardware setup hides consumable entities in the render snapshot while keeping the same world attachments. This lets users focus on modules and tools without destroying the configured labware stack.

In product terms, the hidden group is the labware stack layer: adapters, labware, tip racks, and lids. The hardware layer remains visible and editable through deck slot and hardware mount proxies.
