import type { Transform, Vector3 } from './geometry'

export type ScenePresetId = string

export interface ScenePreset {
  readonly schemaVersion: 1
  readonly id: ScenePresetId
  readonly label: string
  readonly sourceTool?: 'blender' | 'three-editor' | 'spline' | 'manual' | 'unknown'
  readonly unit: 'mm' | 'm'
  readonly rootAsset?: SceneAssetReference
  readonly markers: readonly SceneMarker[]
  readonly cameras?: readonly SceneCameraPreset[]
  readonly lights?: readonly SceneLightPreset[]
  readonly metadata?: Record<string, unknown>
}

export interface SceneAssetReference {
  readonly key: string
  readonly uri: string
  readonly rootNodeName?: string
  readonly transform?: Transform
}

export type SceneMarkerKind =
  | 'device-placement'
  | 'camera-target'
  | 'screen-interaction'
  | 'avatar-spawn'
  | 'navigation-point'
  | 'light-rig'
  | 'annotation'
  | 'custom'

export interface SceneMarker {
  readonly id: string
  readonly kind: SceneMarkerKind
  readonly label: string
  readonly nodeName?: string
  readonly transform: Transform
  readonly accepts?: readonly string[]
  readonly metadata?: Record<string, unknown>
}

export interface SceneCameraPreset {
  readonly id: string
  readonly label: string
  readonly transform: Transform
  readonly target?: Vector3
  readonly fovDeg?: number
  readonly near?: number
  readonly far?: number
}

export interface SceneLightPreset {
  readonly id: string
  readonly label: string
  readonly kind: 'ambient' | 'directional' | 'point' | 'spot' | 'hemisphere' | 'environment'
  readonly transform?: Transform
  readonly color?: string
  readonly intensity?: number
  readonly uri?: string
  readonly metadata?: Record<string, unknown>
}
