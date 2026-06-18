import type { InspectableTargetInfo } from './interaction'
import type { PresentationPlan } from './presentation'
import type { RenderSnapshot } from './render'

export type RendererBackendId = string

export interface RendererPackageManifest {
  readonly id: RendererBackendId
  readonly label: string
  readonly engine: string
  readonly version?: string
  readonly capabilities: RendererCapabilities
}

export interface RendererCapabilities {
  readonly pbrMaterials: boolean
  readonly shadows: boolean
  readonly environmentLighting: boolean
  readonly gltfAssets: boolean
  readonly gltfAnimations: boolean
  readonly instancing: boolean
  readonly postprocessing: boolean
  readonly outlineHighlight: boolean
  readonly materialPicking: boolean
  readonly offscreenThumbnails: boolean
}

export interface RendererMountOptions {
  readonly container: HTMLElement
  readonly onInspectableHover?: (target: InspectableTargetInfo | null) => void
  readonly onInspectableSelect?: (target: InspectableTargetInfo | null) => void
  readonly onRuntimeError?: (error: RendererRuntimeError) => void
}

export interface RendererRuntimeError {
  readonly code:
    | 'asset-load-failed'
    | 'snapshot-apply-failed'
    | 'presentation-unsupported'
    | 'runtime-disposed'
    | 'unknown'
  readonly message: string
  readonly recoverable: boolean
  readonly details?: Record<string, unknown>
}

export interface RendererPickPoint {
  readonly clientX: number
  readonly clientY: number
}

export interface RendererViewState {
  readonly cameraName?: string
  readonly zoom?: number
  readonly pan?: { readonly x: number; readonly y: number }
  readonly orbit?: { readonly x: number; readonly y: number; readonly z?: number }
}

export interface RendererRuntime {
  readonly manifest: RendererPackageManifest

  mount(options: RendererMountOptions): void
  applySnapshot(snapshot: RenderSnapshot): void
  applyPresentation(plan: PresentationPlan): void
  pick(point: RendererPickPoint): InspectableTargetInfo | null
  setViewState?(viewState: RendererViewState): void
  getViewState?(): RendererViewState
  resize?(): void
  dispose(): void
}

export interface RendererPackageFactory {
  readonly manifest: RendererPackageManifest
  createRuntime(): RendererRuntime
}
