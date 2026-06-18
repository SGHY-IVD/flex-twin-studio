# Device Package Contract

A device package registers everything the kernel needs to understand a device family.

## Package Contents

- device id and label
- entity type definitions
- default world factory
- anchor layout
- placement rules
- asset definitions
- optional material catalogs and asset material bindings
- optional action handlers
- optional presentation bindings

## Entity Type Definition

Each entity type defines:

- `id`
- `kind`
- `label`
- `category`
- `assetKey`
- default bounds
- default color
- optional material token defaults
- capabilities
- tags

## Anchors

Anchors describe physical or logical sockets:

- deck slots
- hardware mounts
- stack tops
- gripper sockets
- screen surfaces
- world placement points

Anchors own legality at a coarse level through accepted entity kinds. Detailed legality belongs to rules.

## Material Catalogs

Device packages own device-specific material facts.

A package may bind stable GLB material names such as `MAT_BODY_WHITE`, `MAT_SCREEN_GLASS`, or `MAT_INTERACTIVE_SCREEN` to renderer-neutral `MaterialToken` ids. This gives assets semantic surfaces without forcing a renderer-specific material implementation into the device package.

Device packages may also provide default material tokens for generated placeholder assets, explicit primitives, and asset-error markers. Runtime legality, mode locks, and selection state must stay out of material names and should be expressed through rules, interaction policy, or material overrides.

Material rules are defined in `docs/MATERIAL_SYSTEM_CONTRACT.md`.
Asset file naming, semantic roots, mesh naming, material naming, and GLB audit commands are defined in `docs/ASSET_AUTHORING_AND_VALIDATION.md`.


## FLEX Package

The current package is `opentrons-flex`.

It registers:

- Flex body
- left and right pipette mounts
- gripper mount
- 12 official OT-3/FLEX cutouts
- official cutout fixtures from the local `shared-data/deck/definitions/5/ot3_standard.json` snapshot
- generated module/deck-fixture entity types for all official cutout fixtures
- focused official labware, adapter, tip rack, and lid definitions from the local `shared-data/labware/definitions/2` snapshot
- Flex body/tool GLB assets

Future Opentrons modules and labware should be added through shared-data snapshots and adapter mappings, not special UI cases.

## Official Shared-Data Alignment

The FLEX package treats Opentrons shared-data as the source for physical static facts.
Official shared-data keeps official schemas. Project schemas are for project-owned manifests such as assets, materials, interactions, scenes, and project action sequence boundaries.


Deck data is normalized by:

- `src/devices/flex/officialDeckTypes.ts`
- `src/devices/flex/officialDeckAdapter.ts`
- `src/devices/flex/flexOfficialGeometry.ts`

Labware data is normalized by:

- `src/devices/flex/officialLabwareTypes.ts`
- `src/devices/flex/officialLabwareAdapter.ts`

The package keeps a local snapshot so the app can build and run offline. Updating Opentrons data should be a deliberate snapshot refresh followed by tests, not a runtime network fetch.

Cutout fixtures are installed as business entities:

- normal fixtures produce one entity attached to one cutout
- fixtures that provide multiple addressable areas still remain one entity with multiple owned `aa:*` anchors
- official `fixtureGroup` entries, such as thermocycler rear/front, produce multiple part entities sharing one `fixtureInstanceId`
- replacing or removing any part of a grouped fixture removes the full group

Missing GLB artwork is acceptable only as a pipeline state, not as normal runtime geometry. The registry should either point to a generated placeholder GLB or let projection emit an explicit asset-error renderable with enough bounds to make the problem visible.

FLEX coordinates and asset authoring rules are defined in `docs/COORDINATE_AND_ASSET_CONVENTIONS.md`.

Room, camera, light, and external scene marker authoring is intentionally separate from device packages. That future workflow is reserved in `docs/SCENE_AUTHORING_PIPELINE.md`.
