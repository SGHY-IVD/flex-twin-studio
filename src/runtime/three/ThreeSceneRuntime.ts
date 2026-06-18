import * as THREE from 'three'
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js'
import { HDRLoader } from 'three/examples/jsm/loaders/HDRLoader.js'
import { disposeObjectTree } from './ThreeDisposal'
import { getInspectableHitInfo, getInspectableRoot, type InspectableInfo } from './Inspectable'

interface RuntimeOptions {
  readonly container: HTMLDivElement
  readonly onSelectionChange?: (info: InspectableInfo | null) => void
  readonly hdriUrl?: string
}

export class ThreeSceneRuntime {
  readonly scene = new THREE.Scene()
  readonly camera = new THREE.PerspectiveCamera(42, 1, 1, 5000)
  readonly renderer: THREE.WebGLRenderer
  readonly root = new THREE.Group()

  private readonly container: HTMLDivElement
  private readonly onSelectionChange?: (info: InspectableInfo | null) => void
  private readonly resizeObserver: ResizeObserver
  private readonly pmrem: THREE.PMREMGenerator
  private readonly raycaster = new THREE.Raycaster()
  private readonly pointer = new THREE.Vector2()
  private readonly rotation = { x: -0.86, z: 0.62 }
  private readonly pan = { x: 0, y: 0 }
  private zoom = 2.55
  private frame: number | null = null
  private selected: THREE.Object3D | null = null
  private selectedHit: THREE.Intersection | null = null
  private hover: THREE.Object3D | null = null
  private drag:
    | { readonly x: number; readonly y: number; readonly startX: number; readonly startY: number; readonly pan: boolean }
    | null = null
  private disposed = false

  constructor(options: RuntimeOptions) {
    this.container = options.container
    this.onSelectionChange = options.onSelectionChange
    this.scene.background = new THREE.Color(0xe8edf4)
    this.renderer = new THREE.WebGLRenderer({ antialias: true })
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    this.renderer.outputColorSpace = THREE.SRGBColorSpace
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping
    this.renderer.toneMappingExposure = 1.08
    this.renderer.shadowMap.enabled = true
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap
    this.container.appendChild(this.renderer.domElement)
    this.scene.add(this.root)
    this.addLights()
    this.pmrem = new THREE.PMREMGenerator(this.renderer)
    this.configureEnvironment(options.hdriUrl)
    this.resizeObserver = new ResizeObserver(() => {
      this.resize()
    })
    this.resizeObserver.observe(this.container)
    this.addEvents()
    this.resize()
    this.render()
  }

  dispose(): void {
    if (this.disposed) return
    this.disposed = true
    if (this.frame != null) cancelAnimationFrame(this.frame)
    this.resizeObserver.disconnect()
    this.removeEvents()
    disposeObjectTree(this.root)
    this.pmrem.dispose()
    this.renderer.dispose()
    this.renderer.domElement.remove()
  }

  private addLights(): void {
    this.scene.add(new THREE.AmbientLight(0xffffff, 0.42))
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0xd6deea, 0.72))
    const key = new THREE.DirectionalLight(0xffffff, 2.2)
    key.position.set(-260, 360, 540)
    key.castShadow = true
    key.shadow.mapSize.set(2048, 2048)
    key.shadow.camera.left = -640
    key.shadow.camera.right = 640
    key.shadow.camera.top = 640
    key.shadow.camera.bottom = -640
    this.scene.add(key)
    const rim = new THREE.DirectionalLight(0xb9ddff, 0.72)
    rim.position.set(420, -360, 300)
    this.scene.add(rim)
    const floor = new THREE.Mesh(
      new THREE.PlaneGeometry(1200, 1000),
      new THREE.ShadowMaterial({ color: 0x7b8794, opacity: 0.16 })
    )
    floor.position.set(210, 172, -2)
    floor.receiveShadow = true
    this.scene.add(floor)
  }

  private configureEnvironment(hdriUrl: string | undefined): void {
    const room = new RoomEnvironment()
    this.scene.environment = this.pmrem.fromScene(room, 0.04).texture
    room.dispose()
    if (hdriUrl == null) return
    new HDRLoader().load(
      hdriUrl,
      texture => {
        if (this.disposed) {
          texture.dispose()
          return
        }
        const env = this.pmrem.fromEquirectangular(texture).texture
        this.scene.environment = env
        texture.dispose()
      },
      undefined,
      () => {}
    )
  }

  private resize(): void {
    const width = Math.max(320, this.container.clientWidth)
    const height = Math.max(320, this.container.clientHeight)
    this.renderer.setSize(width, height, false)
    this.camera.aspect = width / height
    this.camera.updateProjectionMatrix()
  }

  private render = (): void => {
    if (this.disposed) return
    const distance = 620 * this.zoom
    this.root.rotation.x = this.rotation.x
    this.root.rotation.z = this.rotation.z
    const target = new THREE.Vector3(this.pan.x, this.pan.y, 120)
    this.camera.position.set(this.pan.x, this.pan.y - distance, distance * 0.78)
    this.camera.lookAt(target)
    this.renderer.render(this.scene, this.camera)
    this.frame = requestAnimationFrame(this.render)
  }

  private pick(event: PointerEvent): { readonly object: THREE.Object3D; readonly hit: THREE.Intersection } | null {
    const bounds = this.renderer.domElement.getBoundingClientRect()
    this.pointer.x = ((event.clientX - bounds.left) / bounds.width) * 2 - 1
    this.pointer.y = -(((event.clientY - bounds.top) / bounds.height) * 2 - 1)
    this.root.updateMatrixWorld(true)
    this.camera.updateMatrixWorld(true)
    this.raycaster.setFromCamera(this.pointer, this.camera)
    const hits = this.raycaster.intersectObjects(this.root.children, true)
    for (const hit of hits) {
      const root = getInspectableRoot(hit.object)
      if (root != null) return { object: root, hit }
    }
    return null
  }

  private setHover(object: THREE.Object3D | null): void {
    if (this.hover === object) return
    this.applyHighlight(this.hover, 'none')
    this.hover = object
    if (object !== this.selected) this.applyHighlight(object, 'hover')
  }

  private setSelected(selection: { readonly object: THREE.Object3D; readonly hit: THREE.Intersection } | null): void {
    const object = selection?.object ?? null
    this.applyHighlight(this.selected, 'none')
    this.selected = object
    this.selectedHit = selection?.hit ?? null
    this.applyHighlight(this.hover, 'hover')
    this.applyHighlight(this.selected, 'selected')
    this.onSelectionChange?.(this.selectedHit == null ? null : getInspectableHitInfo(this.selectedHit))
  }

  private applyHighlight(object: THREE.Object3D | null, mode: 'none' | 'hover' | 'selected'): void {
    if (object == null) return
    object.traverse(child => {
      if (!(child instanceof THREE.Mesh)) return
      if (child.userData.highlightMaterialCloned !== true) {
        child.material = Array.isArray(child.material)
          ? child.material.map(material => material.clone())
          : child.material.clone()
        child.userData.highlightMaterialCloned = true
      }
      const material = child.material
      const materials = Array.isArray(material) ? material : [material]
      materials.forEach(item => {
        if (!(item instanceof THREE.MeshStandardMaterial)) return
        if (item.userData.baseEmissive == null) {
          item.userData.baseEmissive = item.emissive.clone()
          item.userData.baseEmissiveIntensity = item.emissiveIntensity
        }
        if (mode === 'none') {
          item.emissive.copy(item.userData.baseEmissive)
          item.emissiveIntensity = item.userData.baseEmissiveIntensity
        } else {
          item.emissive.set(mode === 'selected' ? 0xffb02e : 0x38bdf8)
          item.emissiveIntensity = mode === 'selected' ? 0.42 : 0.22
        }
      })
    })
  }

  private onPointerDown = (event: PointerEvent): void => {
    this.drag = {
      x: event.clientX,
      y: event.clientY,
      startX: event.clientX,
      startY: event.clientY,
      pan: event.shiftKey || event.button === 1 || event.button === 2,
    }
    this.renderer.domElement.setPointerCapture(event.pointerId)
  }

  private onPointerMove = (event: PointerEvent): void => {
    if (this.drag == null) {
      this.setHover(this.pick(event)?.object ?? null)
      return
    }
    const deltaX = event.clientX - this.drag.x
    const deltaY = event.clientY - this.drag.y
    if (this.drag.pan) {
      this.pan.x -= deltaX * this.zoom * 0.7
      this.pan.y += deltaY * this.zoom * 0.7
    } else {
      this.rotation.z += deltaX * 0.008
      this.rotation.x = Math.max(-1.35, Math.min(-0.35, this.rotation.x + deltaY * 0.006))
    }
    this.drag = { ...this.drag, x: event.clientX, y: event.clientY }
  }

  private onPointerUp = (event: PointerEvent): void => {
    const drag = this.drag
    this.drag = null
    if (this.renderer.domElement.hasPointerCapture(event.pointerId)) {
      this.renderer.domElement.releasePointerCapture(event.pointerId)
    }
    const moved = drag == null ? true : Math.hypot(event.clientX - drag.startX, event.clientY - drag.startY) > 4
    if (!moved && event.button === 0) this.setSelected(this.pick(event))
  }

  private onWheel = (event: WheelEvent): void => {
    event.preventDefault()
    this.zoom = Math.max(0.52, Math.min(3.4, this.zoom + event.deltaY * 0.0014))
  }

  private addEvents(): void {
    const el = this.renderer.domElement
    el.addEventListener('pointerdown', this.onPointerDown)
    el.addEventListener('pointermove', this.onPointerMove)
    el.addEventListener('pointerup', this.onPointerUp)
    el.addEventListener('pointercancel', this.onPointerUp)
    el.addEventListener('wheel', this.onWheel, { passive: false })
    el.addEventListener('contextmenu', preventDefault)
  }

  private removeEvents(): void {
    const el = this.renderer.domElement
    el.removeEventListener('pointerdown', this.onPointerDown)
    el.removeEventListener('pointermove', this.onPointerMove)
    el.removeEventListener('pointerup', this.onPointerUp)
    el.removeEventListener('pointercancel', this.onPointerUp)
    el.removeEventListener('wheel', this.onWheel)
    el.removeEventListener('contextmenu', preventDefault)
  }
}

function preventDefault(event: Event): void {
  event.preventDefault()
}
