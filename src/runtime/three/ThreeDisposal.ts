import * as THREE from 'three'

export function disposeObjectTree(root: THREE.Object3D): void {
  const objects: THREE.Object3D[] = []
  root.traverse(object => {
    objects.push(object)
  })
  objects.forEach(object => {
    if (object instanceof THREE.Mesh || object instanceof THREE.LineSegments) {
      if (object.geometry != null) object.geometry.dispose()
      disposeMaterial(object.material)
    }
  })
}

function disposeMaterial(material: THREE.Material | THREE.Material[]): void {
  if (Array.isArray(material)) {
    material.forEach(item => {
      item.dispose()
    })
  } else {
    material.dispose()
  }
}
