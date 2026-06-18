# Testing Strategy

Tests should protect the framework boundaries first and visual polish second.

Most device logic can be tested without rendering. Renderer tests should verify adapter behavior, not business legality.

## Test Pyramid

```text
Pure kernel tests
  contracts, attachment, transforms, action runner, rule engine, validators

Device package tests
  official data adapters, coordinates, anchors, rules, compatibility, default worlds

Interaction tests
  inspectable targets, policy, UI intents, mode locks, HUD availability

Projection tests
  WorldState -> RenderSnapshot tree, visibility, parent links, fallback renderables

Renderer smoke tests
  backend mounts, applies snapshot, picks targets, disposes cleanly

End-to-end smoke tests
  packaged app opens, renders nonblank scene, basic interaction works
```

## Kernel Tests

Kernel tests must not import device packages, React, or renderer engines.

They should cover:

- entity-anchor attachment invariants
- parent-child derivation
- transform resolution
- action handler registration and execution
- rule engine behavior
- generic validation failures
- render snapshot contract shape

## Device Package Tests

Device package tests may import official data snapshots and package-specific fixtures.

FLEX tests should cover:

- cutout positions from official deck definitions
- addressable areas from official fixtures
- hardware mount positions from official robot data
- labware definition normalization
- adapter/labware/lid stack rules
- module compatibility rules
- 96-channel dual mount ownership
- grouped fixtures such as thermocycler parts
- explicit asset-error renderables for missing GLB registrations, missing URIs, loader failures, and missing root nodes

## Action Source Adapter Tests

Source adapters should be tested as pure compilers.

They should verify:

- accepted input schemas
Schema-driven data should be tested at three levels:

- schema files pass `pnpm.CMD run schemas:audit`
- JSON data files validate before adapter conversion
- adapters convert validated data into kernel contracts without leaking renderer or external-source concepts
- rejected or unsupported commands
- external ID preservation
- deterministic action order
- generated action source metadata
- setup synchronization behavior
- equivalent static and protocol-derived worlds when applicable

These tests should not start Three.js.

## Timeline Tests

Future `ActionTimeline` tests should cover:

- play consumes adjacent actions
- pause blocks future actions and preserves current world
- cancel clears the sequence and preserves current world
- jump recomputes a snap state without historical animation
- reset/home is explicit and not implied by cancel
- command index and action index can differ

## Projection Tests

Projection tests should verify renderer-neutral output.

Examples:

- every `RenderEntity.parentId` exists in the same snapshot
- hidden parents hide descendants
- policy filters interaction proxies without mutating world
- missing resources become asset-error state unless they are generated placeholder GLB assets
- selectable targets are stable and renderer-independent

## Renderer Runtime Tests

Renderer tests should use the `RendererRuntime` contract.

For every backend, test:

- `mount` creates a live runtime
- `applySnapshot` can create, update, and remove entities
- missing assets do not degrade to normal primitives
- `pick` returns inspectable metadata for selectable targets
- `applyPresentation` handles supported steps and reports unsupported ones
- `dispose` releases resources and is idempotent

Renderer smoke tests may use screenshots or canvas pixel checks. They should not assert device legality.

## UI And Interaction Tests

UI tests should focus on policy and intents.

They should verify:

- mode switching clears stale selections
