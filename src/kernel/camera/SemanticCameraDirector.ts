import type { Vector3 } from '../contracts'
import { addVector } from '../geometry/transformMath'
import { DEFAULT_CAMERA_PRESETS } from './presets'
import type {
  CameraDirectorOptions,
  CameraDirectorPort,
  CameraDirectorState,
  CameraDeviceReferenceId,
  CameraFrame,
  CameraIntent,
  CameraPriority,
  CameraResolvedTarget,
  CameraTarget,
  CameraTargetResolutionContext,
  CameraTransition,
  VirtualCameraPreset,
} from './types'

const DEFAULT_DEVICE_REFERENCES: Readonly<Record<CameraDeviceReferenceId, Vector3>> = {
  'deck-center': { x: 209.55, y: 153.5, z: 0 },
  'deck-workspace-center': { x: 209.55, y: 153.5, z: 105 },
  'screen-center': { x: 209.55, y: -118, z: 250 },
  'screen-top': { x: 209.55, y: -118, z: 315 },
  'operator-view-reference': { x: 209.55, y: -420, z: 330 },
}

const PRIORITY_RANK: Record<CameraPriority, number> = {
  'idle-overview': 0,
  'setup-configuration': 10,
  'selection-inspect': 20,
  'active-action-follow': 30,
  'cinematic-action': 40,
  'modal-focus': 50,
  'manual-override': 60,
}

export class SemanticCameraDirector implements CameraDirectorPort {
  private readonly presets: Readonly<Record<string, VirtualCameraPreset>>
  private readonly defaultDeviceReferences: Readonly<Record<CameraDeviceReferenceId, Vector3>>

  constructor(options: CameraDirectorOptions = {}) {
    this.presets = { ...DEFAULT_CAMERA_PRESETS, ...options.presets }
    this.defaultDeviceReferences = { ...DEFAULT_DEVICE_REFERENCES, ...options.defaultDeviceReferences }
  }

  choose(intents: readonly CameraIntent[], state: CameraDirectorState = {}): CameraIntent | null {
    if (intents.length === 0) return null
    const manual = activeManualOverride(state)
    const candidates = manual
      ? intents.filter(intent => intent.priority === 'manual-override' || intent.allowDuringManualOverride === true)
      : intents
    if (candidates.length === 0) return null
    return [...candidates].sort((a, b) => priorityRank(b) - priorityRank(a) || (b.createdAtMs ?? 0) - (a.createdAtMs ?? 0))[0]
  }

  resolve(
    intent: CameraIntent,
    context: CameraTargetResolutionContext = {},
    state: CameraDirectorState = {}
  ): CameraTransition {
    const preset = this.getPreset(intent.presetId)
    const manual = activeManualOverride(state)
    if (manual && intent.priority !== 'manual-override' && intent.allowDuringManualOverride !== true) {
      return {
        intent,
        preset,
        target: resolveTarget(preset.defaultTarget, context, this.defaultDeviceReferences),
        frame: createFrame(preset, resolveTarget(preset.defaultTarget, context, this.defaultDeviceReferences).target),
        blendCurve: preset.feel.blendCurve,
        durationMs: 0,
        accepted: false,
        reason: 'manual-override-active',
      }
    }

    const target = resolveTarget(intent.target, context, this.defaultDeviceReferences)
    const frame = createFrame(preset, target.target)
    return {
      intent,
      preset,
      target,
      frame,
      blendCurve: intent.durationMs === 0 ? 'cut' : preset.feel.blendCurve,
      durationMs: intent.durationMs ?? preset.feel.blendDurationMs,
      accepted: true,
    }
  }

  private getPreset(id: string): VirtualCameraPreset {
    const preset = this.presets[id]
    if (preset == null) return DEFAULT_CAMERA_PRESETS['operator-overview']
    return preset
  }
}

export function createCameraIntent(args: Omit<CameraIntent, 'id'> & { readonly id?: string }): CameraIntent {
  return {
    ...args,
    id: args.id ?? `${args.source}:${args.presetId}:${args.priority}`,
  }
}

export function createFrame(preset: VirtualCameraPreset, target: Vector3): CameraFrame {
  const distance = clamp(preset.distanceMm, preset.constraints.minDistanceMm, preset.constraints.maxDistanceMm)
  const elevation = clamp(preset.elevationDeg, preset.constraints.minElevationDeg, preset.constraints.maxElevationDeg)
  const azimuth = clampAzimuth(preset.azimuthDeg, preset.constraints)
  const position = addVector(target, sphericalOffset(distance, elevation, azimuth))
  return {
    frame: 'device-mm',
    position,
    target,
    fovDeg: preset.fovDeg,
    nearMm: preset.nearMm,
    farMm: preset.farMm,
    presetId: preset.id,
    constraints: preset.constraints,
    feel: preset.feel,
  }
}

export function resolveTarget(
  target: CameraTarget,
  context: CameraTargetResolutionContext,
  defaultReferences: Partial<Record<string, Vector3>> = DEFAULT_DEVICE_REFERENCES
): CameraResolvedTarget {
  if (target.kind === 'world-point') return { target: target.point, source: target, resolved: true, label: target.label }
  if (target.kind === 'device-reference') {
    const point = context.deviceReferences?.[target.referenceId] ?? defaultReferences[target.referenceId] ?? target.fallbackPoint
    return resolvedOrFallback(point, target)
  }
  if (target.kind === 'selection') return resolvedOrFallback(context.selectionPoint ?? target.fallbackPoint, target)
  if (target.kind === 'active-action-target') return resolvedOrFallback(context.activeActionPoint ?? target.fallbackPoint, target)
  if (target.kind === 'entity') return resolvedOrFallback(context.entityPositions?.[target.entityId] ?? target.fallbackPoint, target)
  if (target.kind === 'entity-anchor') {
    const anchorPoint = context.entityAnchors?.[target.entityId]?.[target.anchorId]
    return resolvedOrFallback(anchorPoint ?? context.entityPositions?.[target.entityId] ?? target.fallbackPoint, target)
  }
  return resolvedOrFallback(undefined, target)
}

export function priorityRank(intent: CameraIntent): number {
  return PRIORITY_RANK[intent.priority]
}

export function activeManualOverride(state: CameraDirectorState): boolean {
  const override = state.manualOverride
  if (override?.active !== true) return false
  if (override.expiresAtMs == null) return true
  return (state.nowMs ?? 0) < override.expiresAtMs
}

function resolvedOrFallback(point: Vector3 | undefined, source: CameraTarget): CameraResolvedTarget {
  if (point != null) return { target: point, source, resolved: true }
  return { target: DEFAULT_DEVICE_REFERENCES['deck-workspace-center'], source, resolved: false }
}

function sphericalOffset(distance: number, elevationDeg: number, azimuthDeg: number): Vector3 {
  const elevation = toRadians(elevationDeg)
  const azimuth = toRadians(azimuthDeg)
  const horizontal = Math.cos(elevation) * distance
  return {
    x: Math.sin(azimuth) * horizontal,
    y: -Math.cos(azimuth) * horizontal,
    z: Math.sin(elevation) * distance,
  }
}

function clampAzimuth(value: number, constraints: VirtualCameraPreset['constraints']): number {
  if (constraints.minAzimuthDeg == null || constraints.maxAzimuthDeg == null) return value
  return clamp(value, constraints.minAzimuthDeg, constraints.maxAzimuthDeg)
}

function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value))
}

function toRadians(degrees: number): number {
  return (degrees * Math.PI) / 180
}
