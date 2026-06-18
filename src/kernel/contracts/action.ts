import type { EntityId } from './entity'
import type { Transform } from './geometry'
import type { PresentationPlan } from './presentation'
import type { WorldState } from './world'

export type ActionId = string
export type ActionSourceKind = 'user' | 'protocol' | 'demo' | 'system' | 'recovery'

export interface ActionSource {
  readonly kind: ActionSourceKind
  readonly label?: string
  readonly externalId?: string
}

export interface Action<TPayload = unknown> {
  readonly id: ActionId
  readonly type: string
  readonly payload: TPayload
  readonly source: ActionSource
  readonly createdAt: number
}

export interface ActionContext {
  readonly executionMode: 'snap' | 'animate'
}

export interface ActionResult {
  readonly world: WorldState
  readonly presentation?: PresentationPlan
}

export type ActionHandler<TPayload = unknown> = (
  world: WorldState,
  action: Action<TPayload>,
  context: ActionContext
) => ActionResult

export interface ActionSequence {
  readonly id: string
  readonly label: string
  readonly source: ActionSource
  readonly actions: readonly Action[]
}

export interface MotionIntent {
  readonly kind: 'none' | 'snap' | 'animate'
  readonly entityId?: EntityId
  readonly from?: Transform
  readonly to?: Transform
}
