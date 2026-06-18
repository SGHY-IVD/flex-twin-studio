import type { Action, ActionContext, ActionHandler, ActionResult, WorldState } from '../contracts'

export class ActionRunner {
  private readonly handlers = new Map<string, ActionHandler<any>>()

  register<TPayload>(type: string, handler: ActionHandler<TPayload>): void {
    this.handlers.set(type, handler as ActionHandler<any>)
  }

  apply(world: WorldState, action: Action, context: ActionContext = { executionMode: 'snap' }): ActionResult {
    const handler = this.handlers.get(action.type)
    if (handler == null) {
      throw new Error(`No action handler registered for ${action.type}`)
    }
    return handler(world, action as Action<any>, context)
  }

  applyMany(
    world: WorldState,
    actions: readonly Action[],
    context: ActionContext = { executionMode: 'snap' }
  ): ActionResult {
    return actions.reduce<ActionResult>(
      (current, action) => this.apply(current.world, action, context),
      { world }
    )
  }
}

export function createAction<TPayload>(
  type: string,
  payload: TPayload,
  source: Action['source'] = { kind: 'user' }
): Action<TPayload> {
  return {
    id: `${type}-${Date.now()}-${Math.random().toString(16).slice(2)}`,
    type,
    payload,
    source,
    createdAt: Date.now(),
  }
}
