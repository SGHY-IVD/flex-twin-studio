# Asset Pipeline Contract

This document defines the asset pipeline boundary for FLEX Twin Studio.

The goal is to make asset availability, authoring rules, generated placeholders, validation, and renderer loading explicit before runtime. A user should not discover an invalid asset only after importing it into the application.

## Source Of Truth

Opentrons shared-data is the source of truth for official physical facts:

- deck definitions
- cutout fixtures
- labware definitions
- module dimensions and compatible areas
- pipette and tool identifiers when provided by official data
- protocol analysis payloads when action-system work resumes

FLEX Twin Studio is a 3D projection layer over those facts. It may add project-owned material, interaction, scene, and presentation contracts, but it must not redefine official Opentrons geometry or compatibility data as independent project truth.

Project-owned schemas apply to project-owned data only:

- asset manifests
- material catalogs
- interaction surface maps
- scene presets
- generated catalog metadata
- project action sequence boundaries

Official data is synced or snapshotted, then adapted into the runtime model. Project data is generated or authored against project schemas, then validated before it reaches runtime.

## Asset Source And Build Products

The asset pipeline treats `.blend` as the editable source file and `.glb` as the build product.

```text
official shared-data
  -> template generator
  -> .blend source templates
  -> Blender CLI export
  -> .glb build artifacts
  -> GLB inspection
  -> generated asset catalog / manifest data
  -> schema and asset audits
  -> runtime asset registry
```

Asset authors should edit `.blend` files, not generated `.glb` files or generated manifest data.

Existing `.blend` files are stateful source assets. Template generation may seed a missing file, but it must not overwrite an existing source asset unless a user explicitly requests a force overwrite for a disposable file. Framework changes should be applied through migrations.

The `.blend` file owns:

- mesh authoring
- material slot assignment
- semantic empty/root hierarchy
- optional entity-local animation clips
- human-authored visual refinement

The build pipeline owns:

- GLB export settings
- generated placeholder geometry
- catalog generation
- manifest generation
- validation gates
- warnings for asset hygiene

The runtime owns:

- loading registered assets
- reporting load failures
- renderer-specific material implementation
- renderer-specific fallback for unexpected failures only

## Version Model

Official Opentrons definition versions and 3D visual model versions are separate.

Official definitions use upstream identity:

```text
namespace/loadName/version
```

This version controls physical facts such as dimensions, wells, stacking offsets, roles, and compatibility.

Visual models use project identity:

```text
visualModelKey + visualModelVersion
```

For labware, the default `visualModelKey` is the official `loadName`. Multiple official definition versions may reuse the same visual model when their visible geometry is equivalent. If official data changes in a way that affects physical placement but not appearance, update official adapters and guides without duplicating mesh work. If appearance truly changes, bump the visual model version or create a new visual model key.

Generated `.blend` roots should store both identities:

```text
fdt_official_definition_key
fdt_official_definition_version
fdt_official_schema_version
fdt_visual_model_key
fdt_visual_model_version
fdt_template_version
fdt_authoring_status
```

This lets build tools know which official definition seeded the template while still preserving hand-authored mesh across official data revisions.

## Expected Missing Assets

Expected missing assets must be resolved at build time, not at runtime.

For official entities that do not yet have a refined mesh, the pipeline should generate a valid placeholder `.blend` and export a valid placeholder `.glb` using official dimensions. This placeholder is an intentional asset, not a renderer fallback.

Examples:

- a labware definition without hand-authored mesh receives an equal-size placeholder model
- a module without a final mesh receives an official-dimension block model
- a deck fixture without final visuals receives a generated fixture model

The placeholder must still pass the same structural checks as any other registered asset:

- stable file path
- semantic root node
- valid mesh node names
- valid material names
- expected root transform
- generated catalog entry

Runtime error markers are reserved for unexpected failure cases:

- GLB file exists but cannot be parsed
- renderer asset loader throws
- GPU or browser capability prevents the asset from rendering
- optional LOD or texture is unavailable

This separation prevents the application from hiding asset-pipeline errors behind generic runtime cubes. Normal runtime geometry must come from registered assets or explicit primitives; missing artwork should surface as asset-error state.

## Blender Template Generator

The template generator should create `.blend` sources from official data and project conventions.

For labware, it may use official dimensions, footprint, and well layout to generate:

- a semantic root empty at the installation origin
- a bounds/reference mesh
- semantic anchors for frame, wells, stacking, and gripper interaction derived from official JSON
- material slots using project material names
- optional well markers or helper collections for authoring
- metadata needed by the export and audit tools

Generated anchors are the spatial projection of official data. Mesh topology is visual representation only. A refined asset may show wells with real holes, simplified geometry, normal maps, or textures, but protocol logic should still target generated well/grip/stack anchors rather than mesh vertices.

The first implemented command is:

```powershell
pnpm.CMD run labware:template -- --load-name opentrons_flex_96_tiprack_200ul
```

For device hardware, deck fixtures, tools, and modules, it should create:

- expected semantic root empties
- child empty anchors where the device package expects them
- placeholder mesh sized from official or package data
- material slots for physical surfaces and interaction surfaces

Authors may replace or refine generated mesh geometry, but should preserve semantic roots, anchor empties, and material slot names unless the matching project manifest and tests are updated in the same change.

Template generators should follow an ensure-style workflow: create missing `.blend` sources and skip existing sources. Existing sources should be updated by a non-destructive migration command that adds missing metadata, material slots, or helper empties without modifying authored mesh geometry.

## GLB Export

GLB export should be performed by Blender CLI so export settings are reproducible.

The export command or script should own:

- selected export roots
- unit and axis conversion
- animation export policy
- material export policy
- texture path handling
- compression policy when introduced
- deterministic output paths

Manual GLB export from Blender is acceptable only for temporary inspection. Committed or released GLB files should come from the scripted pipeline.

The first implemented export command is:

```powershell
pnpm.CMD run assets:export:glb -- --blend assets/source/blender/labware/opentrons_flex_96_tiprack_200ul.blend --out assets/models/labware/opentrons_flex_96_tiprack_200ul.glb
```

## GLB Inspection And Catalog Generation

The pipeline may read generated GLB files and derive project catalog data from the asset itself.

GLB inspection may collect:

- node names
- root node existence
- mesh node names
- material names
- animation clip names
- bounding boxes for audit reporting
- file hash or build metadata

GLB inspection should not derive business placement facts from mesh vertices. Placement and compatibility still come from official shared-data, device package anchors, and project rules.

Semantic anchor catalogs are generated by `tools/generate-anchor-catalog.mjs` and validated by `tools/validate-anchor-catalog.mjs`. The catalog preserves root `fdt_*` metadata, anchor groups, explicit `fdt_position_mm` coordinates, and summary counts so asset semantics can be audited before runtime.

Generated catalog or manifest data should be treated as build output unless a specific data file is intentionally hand-authored. If a catalog can be derived from GLB inspection and official data, authors should not maintain a duplicate hand-written JSON file.

## Validation Gates

The asset pipeline should provide gates at multiple stages:

| Stage | Gate | Purpose |
| --- | --- | --- |
| Official data sync | shared-data adapter tests | detect upstream data shape changes |
| Template generation | template audit | ensure generated `.blend` sources contain required roots, anchors, and materials |
| GLB export | export audit | ensure Blender CLI settings are reproducible |
| GLB inspection | asset audit | ensure GLB structure, names, and materials match the project contract |
| Catalog generation | schema validation | ensure generated project data matches project schemas |
| App integration | runtime and render tests | ensure validated assets reconcile into render snapshots without business-rule bypass |

Normal development should run the default asset audit. Release or CI gates should run strict checks for hand-authored semantic assets.

## CI Policy

CI should reject:

- missing generated GLB files for registered assets
- invalid GLB files
- semantic roots that do not exist in GLB
- mesh nodes that violate naming rules for strict assets
- material names that violate project material policy for strict assets
- generated catalogs that do not match their schemas
- stale generated catalog output when source `.blend` or official data changed

CI should allow, with explicit warnings or migration notes:

- known legacy material names during asset migration
- low-quality generated placeholder mesh for entities that have no refined artwork yet
- optional texture or thumbnail absence when the asset contract marks it optional

## Multi-Agent Ownership

Asset-pipeline work should be split by boundary:

- official-data agent: syncs and adapts official shared-data snapshots
- template-generation agent: produces `.blend` templates from official data and project conventions
- asset-authoring agent: edits mesh, UVs, materials, and animation clips inside `.blend`
- export agent: runs Blender CLI export and GLB inspection
- validation agent: runs schema, asset, and integration audits
- renderer agent: implements engine-specific loading, material resolution, and unexpected-failure asset-error rendering

Agents should not bypass another boundary by hand-writing generated output. If an output file is generated, update the generator or source data first.

## Hard Rules

- Do not treat GLB geometry as business source of truth.
- Do not hand-write generated asset catalog data when it can be derived from official data and GLB inspection.
- Do not rely on runtime primitive fallback for known missing official assets; generate placeholder GLB assets or surface explicit asset-error state.
- Do not place official Opentrons data into project schemas.
- Do not encode placement legality in mesh names or material names.
- Do not fix coordinate bugs by moving mesh geometry away from its semantic root.
- Do not commit manually exported GLB files when the scripted Blender export is available.
- Do not let renderer code decide whether an asset is valid for a slot, mount, or stack.


当前甲板、A1 盖板与两款模块的装配验收从仓库根目录运行 `npm run assets:verify:stage`。该命令同时检查正式输出、应用入口和已登记的坐标。见 [阶段验收](../workbenches/flex-lab/lab12/acceptance/README.md)。
