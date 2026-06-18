export type Millimeter = number
export type Seconds = number
export type Degrees = number

export type CoordinateFrame =
  | 'local-mm'
  | 'world-mm'
  | 'device-mm'
  | 'render-mm'
  | 'gltf-meter'

export interface Vector3 {
  readonly x: number
  readonly y: number
  readonly z: number
}

export interface EulerRotationDeg {
  readonly x: Degrees
  readonly y: Degrees
  readonly z: Degrees
  readonly order?: 'XYZ' | 'XZY' | 'YXZ' | 'YZX' | 'ZXY' | 'ZYX'
}

export interface Transform {
  readonly frame: CoordinateFrame
  readonly position: Vector3
  readonly rotation?: EulerRotationDeg
  readonly scale?: Vector3
}

export interface Bounds {
  readonly center: Vector3
  readonly size: Vector3
}
