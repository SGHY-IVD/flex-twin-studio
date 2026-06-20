import type { Vector3 } from '../contracts'

export type CameraPresetId =
  | 'operator-overview'
  | 'deck-configuration'
  | 'inspect-labware'
  | 'inspect-well'
  | 'inspect-module'
  | 'follow-tool'
  | 'gripper-closeup'
  | 'screen-focus'
  | 'cinematic-action'
  | 'debug-free'

export type CameraTarget =
  | { readonly kind: 'world-point'; readonly point: Vector3; readonly label?: string }
  | { readonly kind: 'entity'; readonly entityId: string; readonly fallbackPoint?: Vector3 }
  | { readonly kind: 'entity-anchor'; readonly entityId: string; readonly anchorId: string; readonly fallbackPoint?: Vector3 }
  | { readonly kind: 'selection'; readonly fallbackPoint?: Vector3 }
  | { readonly kind: 'active-action-target'; readonly fallbackPoint?: Vector3 }
  | { readonly kind: 'device-reference'; readonly referenceId: CameraDeviceReferenceId; readonly fallbackPoint?: Vector3 }

export type CameraDeviceReferenceId =
  | 'deck-center'
  | 'deck-workspace-center'
  | 'screen-center'
  | 'screen-top'
  | 'operator-view-reference'

export type CameraIntentSource =
  | 'system-default'
  | 'interaction-selection'
  | 'hud-command'
  | 'action-cue'
  | 'modal-focus'
  | 'manual-control'
  | 'debug-tool'

export type CameraPriority =
  | 'idle-overview'
  | 'setup-configuration'
  | 'selection-inspect'
  | 'active-action-follow'
  | 'cinematic-action'
  | 'modal-focus'
  | 'manual-override'

export type CameraBlendCurve = 'cut' | 'linear' | 'easeInOutCubic' | 'spring' | 'damped-follow'

export interface CameraIntent {
  readonly id: string
  readonly source: CameraIntentSource
  readonly presetId: CameraPresetId
  readonly target: CameraTarget
  readonly priority: CameraPriority
  readonly createdAtMs?: number
  readonly durationMs?: number
  readonly allowDuringManualOverride?: boolean
}

export interface CameraConstraints {
  readonly minDistanceMm: number
  readonly maxDistanceMm: number
  readonly minElevationDeg: number
  readonly maxElevationDeg: number
  readonly azimuthDeg?: number
  readonly minAzimuthDeg?: number
  readonly maxAzimuthDeg?: number
  readonly targetBoundsPaddingMm: number
  readonly preventInsideModel: boolean
  readonly allowUndersideView: boolean
  readonly manualOrbitAllowed: boolean
  readonly manualPanAllowed: boolean
  readonly manualZoomAllowed: boolean
}

export interface CameraFeel {
  readonly damping: number
  readonly inertia: number
  readonly followLag: number
  readonly blendDurationMs: number
  readonly blendCurve: CameraBlendCurve
}

export interface VirtualCameraPreset {
  readonly id: CameraPresetId
  readonly label: string
  readonly description: string
  readonly targetStrategy: 'device-reference' | 'selected-anchor' | 'selected-entity' | 'moving-entity' | 'screen' | 'debug'
  readonly defaultTarget: CameraTarget
  readonly distanceMm: number
  readonly elevationDeg: number
  readonly azimuthDeg: number
  readonly fovDeg: number
  readonly nearMm: number
  readonly farMm: number
  readonly constraints: CameraConstraints
  readonly feel: CameraFeel
}

export interface CameraResolvedTarget {
  readonly target: Vector3
  readonly source: CameraTarget
  readonly resolved: boolean
  readonly label?: string
}

export interface CameraFrame {
  readonly frame: 'device-mm'
  readonly position: Vector3
  readonly target: Vector3
  readonly fovDeg: number
  readonly nearMm: number
  readonly farMm: number
  readonly presetId: CameraPresetId
  readonly constraints: CameraConstraints
  readonly feel: CameraFeel
}

export interface CameraTransition {
  readonly intent: CameraIntent
  readonly preset: VirtualCameraPreset
  readonly target: CameraResolvedTarget
  readonly frame: CameraFrame
  readonly blendCurve: CameraBlendCurve
  readonly durationMs: number
  readonly accepted: boolean
  readonly reason?: string
}

export interface CameraManualOverrideState {
  readonly active: boolean
  readonly startedAtMs?: number
  readonly expiresAtMs?: number
  readonly reason?: 'user-orbit' | 'user-pan' | 'user-zoom' | 'debug-free' | 'unknown'
}

export interface CameraDirectorState {
  readonly activeIntent?: CameraIntent
  readonly manualOverride?: CameraManualOverrideState
  readonly nowMs?: number
}

export interface CameraTargetResolutionContext {
  readonly deviceReferences?: Partial<Record<CameraDeviceReferenceId, Vector3>>
  readonly entityPositions?: Readonly<Record<string, Vector3>>
  readonly entityAnchors?: Readonly<Record<string, Readonly<Record<string, Vector3>>>>
  readonly selectionPoint?: Vector3
  readonly activeActionPoint?: Vector3
}

export interface CameraDirectorOptions {
  readonly presets?: Partial<Record<CameraPresetId, VirtualCameraPreset>>
  readonly defaultDeviceReferences?: Partial<Record<CameraDeviceReferenceId, Vector3>>
}

export interface CameraDirectorPort {
  resolve(intent: CameraIntent, context?: CameraTargetResolutionContext, state?: CameraDirectorState): CameraTransition
  choose(intents: readonly CameraIntent[], state?: CameraDirectorState): CameraIntent | null
}

export interface CameraRigAdapter<NativeFrame = unknown> {
  readonly backendId: string
  applyFrame(frame: CameraFrame): NativeFrame
  applyTransition(transition: CameraTransition): NativeFrame
  getManualOverride?(): CameraManualOverrideState
}
