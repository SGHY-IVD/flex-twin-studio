# Material System Contract

The Flex workbench implements shared finish tokens, per-primitive archetype slots, and portable paint variants. [Mesh and finish authoring standard](FLEX_MESH_AND_FINISH_STANDARD.md)

The material system is the shared language between asset authoring, renderer style, interaction picking, and runtime state presentation.

It must stay split into four concerns:

- asset material slots and names authored in GLB files
- renderer-neutral material tokens and appearance data
- renderer-specific conversion to engine materials, textures, HDR, and shadows
- interaction surface metadata reported from picking

A material may identify a clickable or readable surface, but it must not decide whether an action is legal. Legality belongs to rules, policies, and actions.

## Ownership

### Kernel

The kernel owns the renderer-neutral contract in `src/kernel/contracts/material.ts`.

Kernel material contracts may define:

- `MaterialAppearance` for color, opacity, roughness, metalness, emissive values, clearcoat, transmission, and texture keys
- `MaterialToken` for stable semantic material intent
- `MaterialCatalog` for token and asset material-name bindings
- `MaterialOverride` for theme, state, interaction, debug, or calibration overrides
- `MaterialResolution` for the result of resolving an asset material name or surface region into appearance

Kernel material contracts must not import Three.js, PlayCanvas, Blender, GLTFLoader, or device-specific shared data.

The kernel may also expose renderer-neutral helpers such as material-name surface role inference. These helpers may understand project naming conventions like `MAT_INTERACTIVE_SCREEN`, but they must not create renderer materials.

### Device Package

A device package owns material facts for its assets.

A device package may provide:

- a material catalog for the device family
- bindings from GLB material names to material token ids
- asset-specific surface roles when naming inference is not enough
- default material tokens for generated placeholders, explicit primitives, and asset-error markers
- device-specific texture keys that the renderer can load from package assets

A device package must not provide Three.js material instances.

### Renderer Package

A renderer package owns engine implementation.

A renderer package may:

- convert `MaterialAppearance` to engine material classes
- load textures by `TextureKey`
- decide whether to use Standard, Physical, Basic, or custom shader materials
- implement HDR environment response, tone mapping, shadows, and reflection tuning
- apply material overrides without mutating `WorldState`
- degrade unsupported appearance fields safely

Renderer code must not interpret Opentrons or FLEX business legality from material names.

### Interaction System

The interaction system may consume material-derived surface metadata.

Picking may report:

- selected entity id
- mesh name
- material name
- material index
- inferred or catalog-defined surface role
- region id
- world hit point

The interaction system converts that information into `InteractionTarget` and `UserIntent` values. The policy system then decides what is allowed in the current mode.

## Asset Material Names

Material names in GLB files are stable semantic handles, not final colors.

Project-owned material slots are defined by asset archetype in:

```text
assets/material-archetypes/flex-material-archetypes.json
```

Official Opentrons shared-data does not define materials. Dimensions, wells, deck areas, and compatibility come from official data; material slots are the project's visual and interaction projection layer.

Asset authors may use fewer slots than an archetype provides. New slots should not be invented directly in Blender; add them to the archetype catalog, update tests, then assign them in the `.blend` source. Textures and baked maps may hang under a semantic material slot, but they should not replace stable `MAT_...` names.

Good names:

```text
MAT_BODY_WHITE
MAT_BODY_BLACK_PLASTIC
MAT_RAIL_BRUSHED_METAL
MAT_RUBBER_BLACK
MAT_SCREEN_GLASS
MAT_LED_DIFFUSER
MAT_CLEAR_PLASTIC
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

Bad names:

```text
MAT_CAN_CLICK_WHEN_IDLE
MAT_DISABLED_IN_RUN_MODE
MAT_CURRENTLY_SELECTED
MAT_PROTOCOL_ERROR
```

The first group identifies what a surface is. The second group encodes runtime legality or state and must be represented by rules or material overrides instead.

## Material Tokens

A material token is a renderer-neutral preset plus optional semantic metadata.
Future disk-backed material catalogs should conform to `schemas/material-catalog.schema.json`.


Example intent:

```ts
{
  id: 'flex.body.white-painted-metal',
  label: 'White painted metal',
  family: 'paint',
  semanticKind: 'visual',
  appearance: {
    color: '#f4f6f7',
    roughness: 0.42,
    metalness: 0.18,
    clearcoat: 0.35,
    clearcoatRoughness: 0.32,
  },
}
```

The renderer decides exactly how this becomes an engine material.

## Runtime Overrides

Runtime state should use explicit overrides, not asset material renames.

Examples:

- hover highlight on a surface region
- selected entity outline or glow
- LED state color
- screen content region brightness
- calibration debug coloring
- theme-level contrast changes

Overrides may target an entity, an asset material name, or a surface region.

## Blender Authoring Rules

Use material slots as surface tags.

- Keep structure and material grouping independent.
- Give clickable surfaces their own material slot when the surface role matters.
- Reuse a material name across meshes only when the semantic surface is truly the same.
- Do not split meshes only to change color if a material slot is enough.
- Do not rename stable semantic material slots casually.
- Textures and final PBR values may change behind the same semantic material name.
The GLB-level asset audit and naming rules are defined in `docs/ASSET_AUTHORING_AND_VALIDATION.md`.


This lets one asset support multiple visual themes and interaction modes without changing geometry.

## Render Snapshot Relationship

`RenderEntity.material` remains a lightweight fallback material for generated primitives and interaction proxies.

GLB asset materials should be resolved through material names, catalog bindings, and renderer implementation. A renderer may keep original GLB materials when no catalog binding exists, but it should preserve picking metadata from the asset material name.

## Test Expectations

Changes to material behavior should include tests for the relevant layer:

- kernel contracts stay renderer-neutral
- material name inference maps known names to expected surface roles
- catalog bindings resolve stable material names to tokens
- renderer fallback does not crash when a token uses unsupported appearance fields
- interaction legality is not encoded in material names
- asset material renames update docs and tests together

The minimal boundary tests are `tests/materialBoundary.test.ts` and `tests/materialSemantics.test.ts`.
