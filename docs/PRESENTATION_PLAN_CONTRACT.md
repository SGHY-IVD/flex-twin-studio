# Presentation Plan Contract

Presentation plans are optional visual performances attached to logical actions.

## Purpose

They let the system support rich animation without giving animation clips control over domain truth.

## Step Types

- play entity animation clip
- move entity along path
- highlight entity
- attach at marker
- show placement ghost

## Important Boundary

An entity-local GLB animation may expose markers, but it does not decide world state.

Correct:

```text
CloseGripperAction
  -> applies gripper state
  -> emits play clip "gripper_close"
  -> marker requests a predefined attach step
```

Incorrect:

```text
GLB clip callback mutates WorldState directly
```

## Future Uses

- gripper jaw open/close
- PCR module lid open/close
- module installation animation
- labware placement ghost
- touchscreen transition
- avatar hand interaction
