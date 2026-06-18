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

An adapter should not:

- load renderer objects
- compute engine-specific materials
- mutate anchors or entities directly
- silently skip unsupported source commands
- bake temporary visual offsets into physical facts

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

