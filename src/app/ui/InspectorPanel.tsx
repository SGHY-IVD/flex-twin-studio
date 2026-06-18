import type { WorldState } from '../../kernel'
import type { TargetPolicy } from '../interaction'
import type { AppCopy } from '../i18n'

interface InspectorPanelProps {
  readonly targetId: string | null
  readonly world: WorldState
  readonly policy: TargetPolicy
  readonly copy: AppCopy
  readonly onRemove: (entityId: string) => void
}

export function InspectorPanel({ targetId, world, policy, copy, onRemove }: InspectorPanelProps): JSX.Element | null {
  if (targetId == null) return null
  const entity = world.entities[targetId]
  const anchor = world.anchors[targetId]
  const occupied = anchor?.occupiedBy == null ? null : world.entities[anchor.occupiedBy]
  const display = entity ?? occupied
  if (display == null && anchor == null) return null
  const targetKind = entity != null ? copy.inspector.entity : copy.inspector.anchor
  const anchorState = anchor == null ? null : occupied == null ? copy.inspector.empty : copy.inspector.occupied
  const stateText = anchorState ?? (display == null ? copy.inspector.empty : display.enabled ? copy.inspector.enabled : copy.inspector.disabled)

  return (
    <section className="inspector-panel">
      <header>
        <span>{targetKind}</span>
        <strong>{display?.label ?? anchor?.label}</strong>
      </header>
      <p className="policy-message">{policy.message}</p>
      <dl>
        <div>
          <dt>{copy.inspector.mode}</dt>
          <dd>{policy.mode}</dd>
        </div>
        <div>
          <dt>{copy.inspector.id}</dt>
          <dd>{display?.id ?? anchor?.id}</dd>
        </div>
        <div>
          <dt>{copy.inspector.type}</dt>
          <dd>{display?.typeId ?? anchor?.kind}</dd>
        </div>
        <div>
          <dt>{copy.inspector.state}</dt>
          <dd>{stateText}</dd>
        </div>
        {policy.placementAnchor != null ? (
          <div>
            <dt>{copy.inspector.target}</dt>
            <dd>{policy.placementAnchor.label}</dd>
          </div>
        ) : null}
        {anchor != null ? (
          <div>
            <dt>{copy.inspector.anchor}</dt>
            <dd>{anchor.label}</dd>
          </div>
        ) : null}
      </dl>
      {policy.stackLayers.length > 0 ? (
        <div className="stack-chain">
          <span>{copy.inspector.stack}</span>
          {policy.stackLayers.map(layer => (
            <div key={layer.anchorId} className="stack-layer">
              <strong>{layer.anchorLabel}</strong>
              <em>{layer.entityLabel ?? copy.inspector.empty}</em>
            </div>
          ))}
        </div>
      ) : null}
      {display != null && policy.removal.allowed ? (
        <div className="action-row">
          <button className="danger-button" onClick={() => onRemove(display.id)} type="button">
            {copy.actions.remove}
          </button>
        </div>
      ) : null}
    </section>
  )
}
