import type { CameraConstraints, CameraFeel, CameraPresetId, VirtualCameraPreset } from './types'

const PRODUCT_CONSTRAINTS: CameraConstraints = {
  minDistanceMm: 420,
  maxDistanceMm: 1650,
  minElevationDeg: 24,
  maxElevationDeg: 68,
  minAzimuthDeg: -72,
  maxAzimuthDeg: 72,
  targetBoundsPaddingMm: 80,
  preventInsideModel: true,
  allowUndersideView: false,
  manualOrbitAllowed: true,
  manualPanAllowed: true,
  manualZoomAllowed: true,
}

const PRODUCT_FEEL: CameraFeel = {
  damping: 0.78,
  inertia: 0.16,
  followLag: 0.18,
  blendDurationMs: 620,
  blendCurve: 'easeInOutCubic',
}

const FOLLOW_FEEL: CameraFeel = {
  damping: 0.72,
  inertia: 0.1,
  followLag: 0.32,
  blendDurationMs: 520,
  blendCurve: 'damped-follow',
}

function productPreset(args: {
  readonly id: CameraPresetId
  readonly label: string
  readonly description: string
  readonly targetStrategy: VirtualCameraPreset['targetStrategy']
  readonly defaultTarget: VirtualCameraPreset['defaultTarget']
  readonly distanceMm: number
  readonly elevationDeg: number
  readonly azimuthDeg: number
  readonly fovDeg?: number
  readonly constraints?: Partial<CameraConstraints>
  readonly feel?: Partial<CameraFeel>
}): VirtualCameraPreset {
  return {
    id: args.id,
    label: args.label,
    description: args.description,
    targetStrategy: args.targetStrategy,
    defaultTarget: args.defaultTarget,
    distanceMm: args.distanceMm,
    elevationDeg: args.elevationDeg,
    azimuthDeg: args.azimuthDeg,
    fovDeg: args.fovDeg ?? 42,
    nearMm: 5,
    farMm: 6000,
    constraints: { ...PRODUCT_CONSTRAINTS, ...args.constraints },
    feel: { ...PRODUCT_FEEL, ...args.feel },
  }
}

export const DEFAULT_CAMERA_PRESETS: Readonly<Record<CameraPresetId, VirtualCameraPreset>> = {
  'operator-overview': productPreset({
    id: 'operator-overview',
    label: 'Operator overview',
    description: 'Front-elevated FLEX operator view using the touchscreen height as the real-world reference.',
    targetStrategy: 'device-reference',
    defaultTarget: { kind: 'device-reference', referenceId: 'deck-workspace-center' },
    distanceMm: 1080,
    elevationDeg: 42,
    azimuthDeg: 0,
  }),
  'deck-configuration': productPreset({
    id: 'deck-configuration',
    label: 'Deck configuration',
    description: 'More top-readable guided view for static deck configuration.',
    targetStrategy: 'device-reference',
    defaultTarget: { kind: 'device-reference', referenceId: 'deck-center' },
    distanceMm: 1180,
    elevationDeg: 58,
    azimuthDeg: 0,
    constraints: { minElevationDeg: 34, maxElevationDeg: 74 },
  }),
  'inspect-labware': productPreset({
    id: 'inspect-labware',
    label: 'Inspect labware',
    description: 'Pushes toward selected labware while preserving deck and slot context.',
    targetStrategy: 'selected-anchor',
    defaultTarget: { kind: 'selection' },
    distanceMm: 560,
    elevationDeg: 48,
    azimuthDeg: -18,
    fovDeg: 38,
    constraints: { minDistanceMm: 260, maxDistanceMm: 980, targetBoundsPaddingMm: 38 },
  }),
  'inspect-well': productPreset({
    id: 'inspect-well',
    label: 'Inspect well',
    description: 'Close guided well view with clipping protection.',
    targetStrategy: 'selected-anchor',
    defaultTarget: { kind: 'selection' },
    distanceMm: 260,
    elevationDeg: 56,
    azimuthDeg: -22,
    fovDeg: 34,
    constraints: { minDistanceMm: 160, maxDistanceMm: 520, targetBoundsPaddingMm: 22 },
  }),
  'inspect-module': productPreset({
    id: 'inspect-module',
    label: 'Inspect module',
    description: 'Module-focused view with top state and side volume visible.',
    targetStrategy: 'selected-entity',
    defaultTarget: { kind: 'selection' },
    distanceMm: 660,
    elevationDeg: 38,
    azimuthDeg: -24,
    fovDeg: 40,
    constraints: { minDistanceMm: 340, maxDistanceMm: 1100 },
  }),
  'follow-tool': productPreset({
    id: 'follow-tool',
    label: 'Follow tool',
    description: 'Medium damped follow shot for pipette or gripper motion.',
    targetStrategy: 'moving-entity',
    defaultTarget: { kind: 'active-action-target' },
    distanceMm: 720,
    elevationDeg: 36,
    azimuthDeg: -28,
    fovDeg: 40,
    constraints: { minDistanceMm: 420, maxDistanceMm: 1250 },
    feel: FOLLOW_FEEL,
  }),
  'gripper-closeup': productPreset({
    id: 'gripper-closeup',
    label: 'Gripper closeup',
    description: 'Contextual closeup for gripper pickup and drop moments.',
    targetStrategy: 'moving-entity',
    defaultTarget: { kind: 'active-action-target' },
    distanceMm: 430,
    elevationDeg: 32,
    azimuthDeg: -34,
    fovDeg: 36,
    constraints: { minDistanceMm: 280, maxDistanceMm: 760 },
    feel: { ...FOLLOW_FEEL, blendDurationMs: 420 },
  }),
  'screen-focus': productPreset({
    id: 'screen-focus',
    label: 'Screen focus',
    description: 'Operator-like close view of the onboard touchscreen.',
    targetStrategy: 'screen',
    defaultTarget: { kind: 'device-reference', referenceId: 'screen-center' },
    distanceMm: 420,
    elevationDeg: 22,
    azimuthDeg: 0,
    fovDeg: 35,
    constraints: { minDistanceMm: 260, maxDistanceMm: 760, minElevationDeg: 8, maxElevationDeg: 44 },
  }),
  'cinematic-action': productPreset({
    id: 'cinematic-action',
    label: 'Cinematic action',
    description: 'High-priority guided action presentation view.',
    targetStrategy: 'moving-entity',
    defaultTarget: { kind: 'active-action-target' },
    distanceMm: 620,
    elevationDeg: 40,
    azimuthDeg: -30,
    fovDeg: 38,
    constraints: { minDistanceMm: 300, maxDistanceMm: 1120 },
    feel: { ...FOLLOW_FEEL, blendDurationMs: 720, blendCurve: 'easeInOutCubic' },
  }),
  'debug-free': {
    id: 'debug-free',
    label: 'Debug free camera',
    description: 'Development-only unrestricted camera. Not a product presentation preset.',
    targetStrategy: 'debug',
    defaultTarget: { kind: 'device-reference', referenceId: 'deck-center' },
    distanceMm: 1200,
    elevationDeg: 35,
    azimuthDeg: 0,
    fovDeg: 50,
    nearMm: 1,
    farMm: 10000,
    constraints: {
      minDistanceMm: 20,
      maxDistanceMm: 6000,
      minElevationDeg: -89,
      maxElevationDeg: 89,
      targetBoundsPaddingMm: 0,
      preventInsideModel: false,
      allowUndersideView: true,
      manualOrbitAllowed: true,
      manualPanAllowed: true,
      manualZoomAllowed: true,
    },
    feel: {
      damping: 0.18,
      inertia: 0,
      followLag: 0,
      blendDurationMs: 0,
      blendCurve: 'cut',
    },
  },
}
