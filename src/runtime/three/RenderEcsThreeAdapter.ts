import * as THREE from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import type { Registry, RenderEntity, RenderSnapshot } from '../../kernel'
import type { Vector3 } from '../../kernel'
import { disposeObjectTree } from './ThreeDisposal'
import { setInspectableInfo } from './Inspectable'

export class RenderEcsThreeAdapter {
  private readonly root: THREE.Group
  private readonly registry: Registry
  private readonly viewportCenter: Vector3
  private readonly loader = new GLTFLoader()
  private readonly objects = new Map<string, THREE.Object3D>()

  constructor(args: { readonly root: THREE.Group; readonly registry: Registry; readonly viewportCenter: Vector3 }) {
    this.root = args.root
    this.registry = args.registry
    this.viewportCenter = args.viewportCenter
  }

  reconcile(snapshot: RenderSnapshot): void {
    const nextIds = new Set(Object.keys(snapshot.entities))
    Array.from(this.objects.entries()).forEach(([id, object]) => {
      if (nextIds.has(id)) return
      object.parent?.remove(object)
      disposeObjectTree(object)
      this.objects.delete(id)
    })

    Object.values(snapshot.entities).forEach(entity => {
      const object = this.objects.get(entity.id) ?? this.createObject(entity)
      if (!this.objects.has(entity.id)) this.objects.set(entity.id, object)
      const parent = entity.parentId == null ? this.root : this.objects.get(entity.parentId) ?? this.root
      if (object.parent !== parent) parent.add(object)
      this.updateObject(object, entity)
    })
  }

  dispose(): void {
    Array.from(this.objects.values()).forEach(object => {
      object.parent?.remove(object)
      disposeObjectTree(object)
    })
    this.objects.clear()
  }

  private createObject(entity: RenderEntity): THREE.Object3D {
    const object = new THREE.Group()
    object.name = entity.id
    const visual = makeVisualGroup(entity)
    object.add(visual)
    const assetKey = entity.renderable?.kind === 'asset' ? entity.renderable.assetKey : undefined
    const asset = this.registry.getAsset(assetKey)
    if (entity.renderable?.kind === 'asset-error') {
      addRuntimeAssetErrorObject(visual, entity)
    } else if (entity.renderable?.kind !== 'asset') {
      addPrimitiveObject(visual, entity)
    } else if (asset?.uri != null) {
      this.loader.load(
        `${import.meta.env.BASE_URL}${asset.uri}`,
        gltf => {
          const current = this.objects.get(entity.id)
          if (current == null) {
            disposeObjectTree(gltf.scene)
            return
          }
          const visualRoot = getVisualRoot(current)
          Array.from(visualRoot.children).forEach(child => {
            child.parent?.remove(child)
            disposeObjectTree(child)
          })
          visualRoot.clear()
          if (asset.rootNodeName != null) {
            const rootNode = gltf.scene.getObjectByName(asset.rootNodeName)
            if (rootNode != null && rootNode.parent != null) {
              rootNode.parent.remove(rootNode)
              gltf.scene.clear()
              gltf.scene.add(rootNode)
            } else if (rootNode == null) {
              visualRoot.clear()
              addRuntimeAssetErrorObject(visualRoot, entity)
              return
            }
          }
          applyAssetTransform(gltf.scene, asset.transform)
          visualRoot.add(gltf.scene)
          gltf.scene.traverse(child => {
            if (child instanceof THREE.Mesh) {
              child.castShadow = true
              child.receiveShadow = true
              const materials = Array.isArray(child.material) ? child.material : [child.material]
              materials.forEach(material => {
                if ('side' in material) {
                  material.side = THREE.DoubleSide
                  material.needsUpdate = true
                }
              })
            }
          })
        },
        undefined,
        () => {
          const current = this.objects.get(entity.id)
          if (current == null) return
          const visualRoot = getVisualRoot(current)
          visualRoot.clear()
          addRuntimeAssetErrorObject(visualRoot, entity)
        }
      )
    } else {
      addRuntimeAssetErrorObject(visual, entity)
    }
    return object
  }

  private updateObject(object: THREE.Object3D, entity: RenderEntity): void {
    const position = projectTransformPosition(entity.transform, this.viewportCenter)
    object.position.set(position.x, position.y, position.z)
    if (entity.transform.scale != null) {
      object.scale.set(entity.transform.scale.x, entity.transform.scale.y, entity.transform.scale.z)
    }
    if (entity.transform.rotation != null) {
      object.rotation.set(
        THREE.MathUtils.degToRad(entity.transform.rotation.x),
        THREE.MathUtils.degToRad(entity.transform.rotation.y),
        THREE.MathUtils.degToRad(entity.transform.rotation.z),
        entity.transform.rotation.order ?? 'XYZ'
      )
    }
    setInspectableInfo(
      object,
      entity.selectable?.enabled === true
        ? {
            id: entity.selectable.targetId,
            label: entity.selectable.label,
            sourceEntityId: entity.sourceEntityId,
          }
        : null
    )
  }
}

export function projectDeviceMmToThreePosition(position: Vector3, viewportCenter: Vector3): Vector3 {
  return {
    x: position.x - viewportCenter.x,
    y: position.y - viewportCenter.y,
    z: position.z,
  }
}

function makeVisualGroup(entity: RenderEntity): THREE.Group {
  const visual = new THREE.Group()
  visual.name = `${entity.id}:visual`
  visual.userData.isRenderVisualRoot = true
  return visual
}

function getVisualRoot(object: THREE.Object3D): THREE.Group {
  const existing = object.children.find(child => child.userData.isRenderVisualRoot === true)
  if (existing instanceof THREE.Group) return existing
  const visual = new THREE.Group()
  visual.name = `${object.name}:visual`
  visual.userData.isRenderVisualRoot = true
  object.add(visual)
  return visual
}

function applyAssetTransform(
  object: THREE.Object3D,
  transform: {
    readonly position?: { readonly x: number; readonly y: number; readonly z: number }
    readonly rotation?: {
      readonly x: number
      readonly y: number
      readonly z: number
      readonly order?: 'XYZ' | 'YXZ' | 'ZXY' | 'ZYX' | 'YZX' | 'XZY'
    }
    readonly scale?: { readonly x: number; readonly y: number; readonly z: number }
  } | undefined
): void {
  if (transform?.position != null) {
    object.position.set(transform.position.x, transform.position.y, transform.position.z)
  }
  if (transform?.scale != null) {
    object.scale.set(transform.scale.x, transform.scale.y, transform.scale.z)
  }
  if (transform?.rotation != null) {
    object.rotation.set(
      THREE.MathUtils.degToRad(transform.rotation.x),
      THREE.MathUtils.degToRad(transform.rotation.y),
      THREE.MathUtils.degToRad(transform.rotation.z),
      transform.rotation.order ?? 'XYZ'
    )
  }
}

function addPrimitiveObject(group: THREE.Group, entity: RenderEntity): void {
  const renderable = entity.renderable?.kind === 'asset' ? entity.renderable.fallback : entity.renderable?.kind === 'asset-error' ? entity.renderable.fallback : entity.renderable
  const material = makeFallbackMaterial(entity)
  let mesh: THREE.Mesh
  if (renderable?.kind === 'cylinder') {
    mesh = new THREE.Mesh(new THREE.CylinderGeometry(renderable.radius, renderable.radius, renderable.height, 32), material)
  } else if (renderable?.kind === 'cone') {
    mesh = new THREE.Mesh(new THREE.ConeGeometry(renderable.radius, renderable.height, 32), material)
  } else {
    const size = renderable?.kind === 'box' ? renderable.size : { x: 24, y: 24, z: 24 }
    mesh = new THREE.Mesh(new THREE.BoxGeometry(size.x, size.y, size.z), material)
  }
  if (entity.visualOffset != null) {
    mesh.position.set(entity.visualOffset.x, entity.visualOffset.y, entity.visualOffset.z)
  }
  mesh.castShadow = true
  mesh.receiveShadow = true
  if (entity.kind === 'interaction-proxy') {
    mesh.renderOrder = 20
    mesh.castShadow = false
    mesh.receiveShadow = false
    const edges = new THREE.LineSegments(
      new THREE.EdgesGeometry(mesh.geometry),
      new THREE.LineBasicMaterial({
        color: new THREE.Color(entity.material?.edgeColor ?? '#ffffff'),
        transparent: true,
        opacity: entity.material?.edgeOpacity ?? 0.48,
        depthTest: false,
      })
    )
    edges.position.copy(mesh.position)
    edges.renderOrder = 21
    group.add(edges)
  }
  group.add(mesh)
}

function addRuntimeAssetErrorObject(group: THREE.Group, entity: RenderEntity): void {
  const renderable = entity.renderable?.kind === 'asset' ? entity.renderable.fallback : entity.renderable?.kind === 'asset-error' ? entity.renderable.fallback : undefined
  const material = new THREE.MeshBasicMaterial({
    color: new THREE.Color('#ff315a'),
    transparent: true,
    opacity: 0.82,
    depthWrite: false,
  })
  const size = renderable?.kind === 'box' ? renderable.size : { x: 34, y: 34, z: 34 }
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(size.x, size.y, size.z), material)
  mesh.name = `${entity.id}:runtime-asset-error`
  mesh.renderOrder = 40
  if (entity.visualOffset != null) {
    mesh.position.set(entity.visualOffset.x, entity.visualOffset.y, entity.visualOffset.z)
  }
  const edges = new THREE.LineSegments(
    new THREE.EdgesGeometry(mesh.geometry),
    new THREE.LineBasicMaterial({
      color: new THREE.Color('#ffffff'),
      transparent: true,
      opacity: 0.9,
      depthTest: false,
    })
  )
  edges.position.copy(mesh.position)
  edges.renderOrder = 41
  group.add(mesh)
  group.add(edges)
}

function makeFallbackMaterial(entity: RenderEntity): THREE.Material {
  const color = new THREE.Color(entity.material?.color ?? '#8fa3b8')
  if (entity.kind === 'interaction-proxy') {
    const opacity = entity.material?.opacity ?? 0.08
    return new THREE.MeshBasicMaterial({
      color,
      opacity,
      transparent: opacity < 1,
      depthWrite: false,
      depthTest: true,
    })
  }

  const opacity = entity.material?.opacity ?? 1
  return new THREE.MeshStandardMaterial({
    color,
    roughness: entity.material?.roughness ?? 0.52,
    metalness: entity.material?.metalness ?? 0.06,
    opacity,
    transparent: opacity < 1,
    depthWrite: opacity >= 1,
  })
}

function projectTransformPosition(
  transform: RenderEntity['transform'],
  viewportCenter: Vector3
): Vector3 {
  if (transform.frame === 'local-mm' || transform.frame === 'render-mm') {
    return transform.position
  }
  return projectDeviceMmToThreePosition(transform.position, viewportCenter)
}
