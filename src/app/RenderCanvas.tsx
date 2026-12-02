import { useEffect, useMemo, useRef, useState } from 'react'
import type { InspectableTargetInfo, Material, Registry, WorldState } from '../kernel'
import type { Vector3 } from '../kernel'
import { projectWorldToRender } from '../kernel'
import { RenderEcsThreeAdapter, ThreeSceneRuntime } from '../runtime/three'

interface RenderCanvasProps {
  readonly unavailableMessage: string
  readonly registry: Registry
  readonly world: WorldState
  readonly viewportCenter: Vector3
  readonly shouldShowEntity?: (entityId: string, world: WorldState) => boolean
  readonly shouldShowAnchorProxy?: (anchorId: string, world: WorldState) => boolean
  readonly getAnchorProxyMaterial?: (anchorId: string, world: WorldState) => Material | undefined
  readonly onInspectableSelect: (info: InspectableTargetInfo | null) => void
}

export function RenderCanvas({
  unavailableMessage,
  registry,
  world,
  viewportCenter,
  shouldShowEntity,
  shouldShowAnchorProxy,
  getAnchorProxyMaterial,
  onInspectableSelect,
}: RenderCanvasProps): JSX.Element {
  const [unavailable, setUnavailable] = useState(false)
  const containerRef = useRef<HTMLDivElement>(null)
  const runtimeRef = useRef<ThreeSceneRuntime | null>(null)
  const adapterRef = useRef<RenderEcsThreeAdapter | null>(null)
  const onInspectableSelectRef = useRef(onInspectableSelect)
  const snapshot = useMemo(
    () => projectWorldToRender(world, registry, {
      shouldShowEntity,
      shouldShowAnchorProxy,
      getAnchorProxyMaterial,
    }),
    [getAnchorProxyMaterial, registry, shouldShowAnchorProxy, shouldShowEntity, world]
  )

  useEffect(() => {
    onInspectableSelectRef.current = onInspectableSelect
  }, [onInspectableSelect])

  useEffect(() => {
    const container = containerRef.current
    if (container == null) return
    let runtime: ThreeSceneRuntime
    try {
      runtime = new ThreeSceneRuntime({
        container,
        hdriUrl: `${import.meta.env.BASE_URL}hdri/studio.hdr`,
        onSelectionChange: info => onInspectableSelectRef.current(info),
      })
    } catch (error) {
      console.error('Could not initialize the 3D viewport', error)
      setUnavailable(true)
      return
    }
    setUnavailable(false)
    const adapter = new RenderEcsThreeAdapter({ root: runtime.root, registry, viewportCenter })
    runtimeRef.current = runtime
    adapterRef.current = adapter
    return () => {
      adapter.dispose()
      runtime.dispose()
      adapterRef.current = null
      runtimeRef.current = null
    }
  }, [registry, viewportCenter])

  useEffect(() => {
    adapterRef.current?.reconcile(snapshot)
  }, [snapshot])

  return (
    <div ref={containerRef} className="render-canvas">
      {unavailable && <p className="viewport-unavailable" role="status">{unavailableMessage}</p>}
    </div>
  )
}
