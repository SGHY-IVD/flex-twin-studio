# Schema Driven Strategy

FLEX Twin Studio uses a schema-driven strategy for project-owned data that should be portable, generated, audited, or edited outside TypeScript.

There are two data lanes.

## Official Data Lane

Official Opentrons data keeps official Opentrons schemas and official semantics. Examples include shared-data deck definitions, robot definitions, labware definitions, protocol schemas, and command analysis payloads.

For this lane, we do not redefine the source schema, copy official strategy, or create parallel project schemas. We sync or snapshot official data, preserve official identifiers, and adapt the official payload into our runtime model. The official data is assumed to have passed the official validation flow upstream.

## Project Data Lane

Project-owned data uses project-owned schemas. This includes asset manifests, material catalogs, interaction surface maps, scene presets, and project action sequence boundaries.

The pattern is:

```text
JSON Schema -> JSON data -> validator -> adapter/normalizer -> TypeScript runtime model
```

The schema defines the contract. JSON carries facts. Validators catch malformed data early. Adapters convert validated data into kernel contracts such as `WorldState`, `ActionSequence`, `MaterialCatalog`, and render inputs.

## What Belongs In Schema

Use project JSON Schema for project data that is authored, generated, audited, or exchanged:

- asset manifests
- material catalogs
- interaction surface maps
- device package manifests
- scene presets
- action sequences from demo, protocol, screen, or system sources
- protocol-analysis adapter normalized outputs when they are project-owned

Do not create project schemas that duplicate official Opentrons schemas. Prefer official data plus adapter tests.

Do not put imperative behavior in schema. Code still owns algorithms, placement rules, action handlers, renderer implementations, and protocol compilers.

## Current Schemas

Schemas live in `schemas/`.

| Schema | Purpose |
| --- | --- |
| `asset-manifest.schema.json` | GLB asset manifests, semantic roots, required nodes/materials, and fallbacks. |
| `material-catalog.schema.json` | Renderer-neutral material tokens and asset material bindings. |
| `interaction-surface.schema.json` | Surface role mapping from mesh/material/region metadata into interaction concepts. |
| `device-package.schema.json` | Device package manifest and links to package data manifests. |
| `action-sequence.schema.json` | External or generated action sequence boundary before runtime execution. |
| `asset-anchor-catalog.schema.json` | Generated GLB semantic anchor catalog, including asset metadata, anchor groups, anchor positions, and audit summaries. |

These are v1 contracts. Breaking changes require a new `schemaVersion` and migration notes.

## Layer Boundary

```text
schemas/
  Defines portable data contracts.

data json files
  Fill those contracts with facts.

adapters/normalizers
  Convert validated data into TypeScript runtime contracts.

kernel contracts
  Define in-memory model shapes used by app logic.
```

A renderer must not read device JSON directly. A UI panel must not mutate JSON-derived world state directly. External data enters through either an official-data adapter or a project-schema validator and adapter.

## Validation Policy

Schema files themselves must pass:

```powershell
pnpm.CMD run schemas:audit
```

The audit checks that schema files are valid JSON, use JSON Schema draft 2020-12, have project `$id` values, require `schemaVersion`, and only use resolvable local `$ref` values.

## Migration Plan
Do not migrate everything at once, and do not migrate official source data into project schemas.

1. Keep TypeScript runtime contracts stable.
2. Add schemas for future project-owned disk data boundaries.
3. Add sample JSON manifests only when a feature needs them.
4. Validate JSON data before adapter conversion.
5. Replace hard-coded TypeScript facts with generated or imported normalized project data only when it reduces maintenance risk.

The first practical migrations should be FLEX material catalogs, semantic device asset manifests, and interaction surface maps. Action sequence schema should remain mostly a boundary contract until action-system work resumes.

## Hard Rules

- Do not duplicate official Opentrons schemas in project schemas.
- Do not bypass schema validation for project-owned disk or external JSON data.
- Do not put renderer-specific classes, Three.js values, or WebGL concepts into project schemas.
- Do not put Opentrons raw payloads directly into kernel contracts; adapt them first.
- Do not make schema files depend on local absolute paths.
- Do not encode runtime legality in asset, material, or interaction data. Legality belongs to rules and policies.

