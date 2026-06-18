import * as THREE from 'three'
import {
  inferRegionIdFromMaterialName,
  inferSurfaceRoleFromMaterialName,
  type InspectableSurfaceInfo,
  type InspectableTargetInfo,
} from '../../kernel'

export type InspectableInfo = InspectableTargetInfo

const INSPECTABLE_KEY = 'inspectableInfo'

export function setInspectableInfo(object: THREE.Object3D, info: InspectableInfo | null): void {
  if (info == null) {
    delete object.userData[INSPECTABLE_KEY]
  } else {
    object.userData[INSPECTABLE_KEY] = info
  }
}

export function getInspectableInfo(object: THREE.Object3D | null): InspectableInfo | null {
  return (object?.userData[INSPECTABLE_KEY] as InspectableInfo | undefined) ?? null
}

export function getInspectableHitInfo(hit: THREE.Intersection): InspectableInfo | null {
  const root = getInspectableRoot(hit.object)
  const baseInfo = getInspectableInfo(root)
  if (baseInfo == null) return null
  return {
    ...baseInfo,
    surface: getSurfaceInfo(hit),
  }
}

export function getInspectableRoot(object: THREE.Object3D): THREE.Object3D | null {
  let current: THREE.Object3D | null = object
  while (current != null) {
    if (current.visible === false) return null
    if (current.userData[INSPECTABLE_KEY] != null) return current
    current = current.parent
  }
  return null
}

function getSurfaceInfo(hit: THREE.Intersection): InspectableSurfaceInfo {
  const mesh = hit.object
  const material = mesh instanceof THREE.Mesh ? getHitMaterial(mesh, hit.face?.materialIndex) : undefined
  const materialName = material?.name === '' ? undefined : material?.name
  return {
    meshName: mesh.name === '' ? undefined : mesh.name,
    materialName,
    materialIndex: hit.face?.materialIndex,
    regionRole: inferSurfaceRoleFromMaterialName(materialName),
    regionId: inferRegionIdFromMaterialName(materialName),
    worldPoint: {
      x: hit.point.x,
      y: hit.point.y,
      z: hit.point.z,
    },
  }
}

function getHitMaterial(mesh: THREE.Mesh, materialIndex: number | undefined): THREE.Material | undefined {
  if (Array.isArray(mesh.material)) {
    return mesh.material[materialIndex ?? 0]
  }
  return mesh.material
}
