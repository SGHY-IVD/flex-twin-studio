# Rule Engine Contract

The rule engine answers whether an action is legal in the current world.

## Responsibilities

- placement legality
- stacking legality
- hardware mount legality
- action preconditions
- configuration validation

## Examples

- A module must sit on a deck slot.
- A gripper must sit on the extension mount.
- A tip rack can sit on a deck slot or compatible stack top.
- An occupied anchor cannot accept a second entity.

## Future Extensions

Rules can later read official Opentrons shared data:

- deck definitions
- module footprints
- adapter compatibility
- labware definitions
- pipette requirements

The UI should never duplicate those rules.
