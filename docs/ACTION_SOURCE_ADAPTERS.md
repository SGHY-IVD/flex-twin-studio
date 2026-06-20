# Action Source Adapters

Every external or user-facing action source must enter the device world through project actions.

```text
External source -> Source adapter -> ActionSequence -> ActionRunner -> WorldState
```

No source may mutate `WorldState` directly. No source may call renderer APIs directly.

## Source Types

Reserved source families:

- user configuration intents
- official Opentrons protocol analysis
- project demo scripts
- device screen events
- system initialization and home commands
- future recovery plans
- future avatar/operator events
- future external equipment scripts

These sources can have very different input formats, but their output boundary is the same: `ActionSequence`.

## Adapter Responsibilities

An action source adapter should:

- validate its input shape
- preserve external IDs for debugging and traceability
- classify unsupported operations explicitly
- compile semantic source operations into project actions
- attach `source.kind` and `source.externalId`
- produce deterministic action order
- optionally attach presentation hints or labels
- express movement targets as entity anchors plus optional offsets whenever the source contains semantic location data

An adapter should not:

- load renderer objects
- compute engine-specific materials
- mutate anchors or entities directly
- silently skip unsupported source commands
- bake temporary visual offsets into physical facts
- forward raw coordinates directly to renderer transforms when a semantic target can be resolved through the business world

## Official Protocol Analysis Adapter

The future Opentrons adapter should follow:

```text
CompletedProtocolAnalysis / ProtocolAnalysisOutput
  -> ProtocolAnalysisAdapter
  -> OfficialCommandNormalizer
  -> CommandToWorldInitializer
  -> CommandToActionSequenceCompiler
```

Official commands are semantic commands, not motor trajectories. They should be compiled into project actions that mutate the same `WorldState` used by static setup.

The protocol adapter should use official analysis as the dynamic source of truth, not as a renderer-control feed. For well, labware, module, slot, addressable-area, and location-sequence commands, prefer semantic targets:

```text
pipette -> labware plate-1 -> well A1 -> bottom -> offset z +1 mm
gripper -> labware plate-1 -> grip center
labware plate-1 -> deck slot B2 -> placement origin
```

The project then resolves those targets through `WorldState`, generated anchors, official shared-data, and device geometry.

Official coordinates are allowed when the command itself is coordinate-based, when semantic target data is absent, or when validating/debugging project-resolved coordinates. They are not the default motion source.

Required preserved data:

- command id
- command type
- command params
- command result
- loaded labware/module/pipette ids
- labware definitions and offsets
- location sequences
- command annotations
- analysis errors

## Demo Script Adapter

Demo scripts are project-defined sources used for presentation or testing.

They should still compile into `ActionSequence` instead of controlling renderer objects.

Good demo source:

```text
move tool to A1
pick up labware with gripper
open module lid
```

Better demo source shape:

```text
move pipette:left to labware:plate-1 well:A1 bottom offset z:1
attach tip from tiprack:tips-1 well:H12 to pipette:left nozzle:A1
move gripper:flex to labware:plate-1 grip:center
```

Bad demo source:

```text
set Three mesh position to x/y/z
```

## Screen Event Adapter

Device screens are interactive surfaces.

A screen event adapter may translate screen-region clicks into actions:

- run protocol
- home device
- open settings HUD
- start demo
- inspect module status

The screen is not a special bypass. It is just another action source.

## System Adapter

System actions include explicit initialization, home, reset, and mode-lock behavior.

Important semantic rule:

