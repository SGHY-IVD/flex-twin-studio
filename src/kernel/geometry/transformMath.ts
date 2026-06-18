import type { Transform, Vector3 } from '../contracts'

export const ZERO_VECTOR: Vector3 = { x: 0, y: 0, z: 0 }
export const ONE_VECTOR: Vector3 = { x: 1, y: 1, z: 1 }

export function makeIdentityTransform(frame: Transform['frame'] = 'device-mm'): Transform {
  return {
    frame,
    position: ZERO_VECTOR,
  }
}

export function addVector(a: Vector3, b: Vector3): Vector3 {
  return {
    x: a.x + b.x,
    y: a.y + b.y,
    z: a.z + b.z,
  }
}

export function subtractVector(a: Vector3, b: Vector3): Vector3 {
  return {
    x: a.x - b.x,
    y: a.y - b.y,
    z: a.z - b.z,
  }
}

export function multiplyVector(a: Vector3, b: Vector3): Vector3 {
  return {
    x: a.x * b.x,
    y: a.y * b.y,
    z: a.z * b.z,
  }
}

export function withFrame(transform: Transform, frame: Transform['frame']): Transform {
  return {
    ...transform,
    frame,
  }
}

export function addBoundsCenter(transform: Transform, center: Vector3 | undefined): Transform {
  if (center == null) return transform
  return {
    ...transform,
    position: addVector(transform.position, center),
  }
}

export function composeTransforms(parent: Transform, child: Transform | undefined): Transform {
  if (child == null) return parent
  return {
    frame: parent.frame,
    position: addVector(parent.position, child.position),
    rotation:
      parent.rotation == null && child.rotation == null
        ? undefined
        : {
            x: (parent.rotation?.x ?? 0) + (child.rotation?.x ?? 0),
            y: (parent.rotation?.y ?? 0) + (child.rotation?.y ?? 0),
            z: (parent.rotation?.z ?? 0) + (child.rotation?.z ?? 0),
            order: child.rotation?.order ?? parent.rotation?.order,
          },
    scale:
      parent.scale == null && child.scale == null
        ? undefined
        : multiplyVector(parent.scale ?? ONE_VECTOR, child.scale ?? ONE_VECTOR),
  }
}

export function toLocalRenderTransform(transform: Transform): Transform {
  return {
    ...transform,
    frame: 'local-mm',
  }
}
