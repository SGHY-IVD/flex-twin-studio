import { useMemo, useState } from 'react'
import type { EntityTypeDefinition } from '../../kernel'
import type { PlaceableItem, ReplaceableItem } from '../interaction'
import type { AppCopy } from '../i18n'

interface LibraryPanelProps {
  readonly activeAnchorLabel: string | null
  readonly lockedMessage?: string | null
  readonly placeableItems: readonly PlaceableItem[]
  readonly replaceableItems: readonly ReplaceableItem[]
  readonly copy: AppCopy
  readonly onSelect: (definition: EntityTypeDefinition, anchorId: string) => void
  readonly onReplace: (entityId: string, definition: EntityTypeDefinition) => void
}

export function LibraryPanel(props: LibraryPanelProps): JSX.Element | null {
  const { activeAnchorLabel, lockedMessage, placeableItems, replaceableItems, copy, onSelect, onReplace } = props
  const [query, setQuery] = useState('')
  const normalizedQuery = query.trim().toLowerCase()
  const filteredPlaceableItems = useMemo(
    () => placeableItems.filter(item => matchesQuery(item.definition, normalizedQuery)),
    [normalizedQuery, placeableItems]
  )
  const filteredReplaceableItems = useMemo(
    () => replaceableItems.filter(item => matchesQuery(item.definition, normalizedQuery)),
    [normalizedQuery, replaceableItems]
  )
  const hasPlacement = activeAnchorLabel != null && placeableItems.length > 0
  const hasReplacement = replaceableItems.length > 0

  if (!hasPlacement && !hasReplacement) {
    return lockedMessage == null ? null : (
      <section className="library-panel library-panel-locked">
        <header>
          <span>{activeAnchorLabel == null ? copy.library.placementLocked : copy.library.noCompatibleItems}</span>
          <strong>{activeAnchorLabel ?? copy.library.occupiedAnchor}</strong>
        </header>
        <p>{lockedMessage}</p>
      </section>
    )
  }

  return (
    <section className="library-panel">
      <label className="library-search">
        <span>{copy.library.search}</span>
        <input
          type="search"
          value={query}
          onChange={event => setQuery(event.currentTarget.value)}
          placeholder={copy.library.searchPlaceholder}
        />
      </label>
      {hasPlacement ? (
        <>
          <header>
            <span>{copy.library.placementLibrary}</span>
            <strong>{activeAnchorLabel}</strong>
          </header>
          <LibraryGroups
            copy={copy}
            emptyMessage={normalizedQuery.length > 0 ? copy.library.noPlacementMatch : undefined}
            items={filteredPlaceableItems.map(item => ({
              key: `${item.anchorId}:${item.definition.id}`,
              definition: item.definition,
              subtitle: getCategoryLabel(item.definition.category, copy),
              tier: getCandidateTier(item),
              onClick: () => onSelect(item.definition, item.anchorId),
            }))}
          />
        </>
      ) : null}
      {hasReplacement ? (
        <>
          <header>
            <span>{copy.library.replaceLibrary}</span>
            <strong>{replaceableItems[0].anchorId}</strong>
          </header>
          <LibraryGroups
            copy={copy}
            emptyMessage={normalizedQuery.length > 0 ? copy.library.noReplacementMatch : undefined}
            items={filteredReplaceableItems.map(item => ({
              key: `${item.entityId}:${item.definition.id}`,
              definition: item.definition,
              subtitle: `${copy.library.replacePrefix} ${getCategoryLabel(item.definition.category, copy)}`,
              tier: getCandidateTier(item),
              onClick: () => onReplace(item.entityId, item.definition),
            }))}
          />
        </>
      ) : null}
    </section>
  )
}

interface LibraryGroupItem {
  readonly key: string
  readonly definition: EntityTypeDefinition
  readonly subtitle: string
  readonly tier: CandidateTier
  onClick(): void
}

type CandidateTier = 'recommended' | 'compatible'

function LibraryGroups({
  items,
  emptyMessage,
  copy,
}: {
  readonly items: readonly LibraryGroupItem[]
  readonly emptyMessage?: string
  readonly copy: AppCopy
}): JSX.Element {
  const [expandedCategories, setExpandedCategories] = useState<Readonly<Record<string, boolean>>>({})
  if (items.length === 0) {
    return <p className="library-empty">{emptyMessage ?? copy.library.noCompatibleItem}</p>
  }

  const hasSearch = emptyMessage != null
  const sections = groupByTier(items)
  return (
    <div className="library-groups">
      {sections.map(section => {
        const groups = groupByCategory(section.items)
        return (
          <section key={section.tier} className={`library-section library-section-${section.tier}`}>
            <header className="library-section-header">
              <span>{getTierLabel(section.tier, copy)}</span>
              <em>{section.items.length}</em>
            </header>
            {groups.map(group => {
              const expansionKey = `${section.tier}:${group.category}`
              const expanded = hasSearch || expandedCategories[expansionKey] === true
              return (
                <section key={group.category} className="library-group">
                  <button
                    className="library-category-button"
                    onClick={() => setExpandedCategories(current => ({
                      ...current,
                      [expansionKey]: !expanded,
                    }))}
                    type="button"
                  >
                    <span>{expanded ? copy.library.hide : copy.library.show}</span>
                    <strong>{getCategoryLabel(group.category, copy)}</strong>
                    <em>{group.items.length}</em>
                  </button>
                  {expanded ? (
                    <div className="library-grid">
                      {group.items.map(item => (
                        <button key={item.key} className="library-item" onClick={item.onClick} type="button">
                          <span
                            className={item.definition.thumbnailUrl == null ? 'library-thumb library-thumb-fallback' : 'library-thumb'}
                            style={{ backgroundColor: item.definition.thumbnailUrl == null ? item.definition.defaultColor : undefined }}
                          >
                            {item.definition.thumbnailUrl == null ? null : (
                              <img src={item.definition.thumbnailUrl} alt="" loading="lazy" />
                            )}
                          </span>
                          <span>
                            <strong>{item.definition.label}</strong>
                            <em>{item.subtitle}</em>
                          </span>
                        </button>
                      ))}
                    </div>
                  ) : null}
                </section>
              )
            })}
          </section>
        )
      })}
    </div>
  )
}

function matchesQuery(definition: EntityTypeDefinition, normalizedQuery: string): boolean {
  if (normalizedQuery.length === 0) return true
  return [
    definition.id,
    definition.label,
    definition.category,
    ...(definition.tags ?? []),
  ].some(value => value.toLowerCase().includes(normalizedQuery))
}

function groupByCategory(items: readonly LibraryGroupItem[]): Array<{
  readonly category: string
  readonly items: readonly LibraryGroupItem[]
}> {
  const groups = new Map<string, LibraryGroupItem[]>()
  items.forEach(item => {
    const category = item.definition.category
    groups.set(category, [...(groups.get(category) ?? []), item])
  })
  return Array.from(groups.entries())
    .map(([category, groupedItems]) => ({
      category,
      items: groupedItems,
    }))
    .sort((a, b) => getCategoryOrder(a.category) - getCategoryOrder(b.category) || a.category.localeCompare(b.category))
}

function groupByTier(items: readonly LibraryGroupItem[]): Array<{
  readonly tier: CandidateTier
  readonly items: readonly LibraryGroupItem[]
}> {
  const recommended = items.filter(item => item.tier === 'recommended')
  const compatible = items.filter(item => item.tier === 'compatible')
  const sections: Array<{
    readonly tier: CandidateTier
    readonly items: readonly LibraryGroupItem[]
  }> = []
  if (recommended.length > 0) sections.push({ tier: 'recommended', items: recommended })
  if (compatible.length > 0) sections.push({ tier: 'compatible', items: compatible })
  return sections
}

function getCandidateTier(item: PlaceableItem | ReplaceableItem): CandidateTier {
  const candidate = item as {
    readonly recommended?: boolean
    readonly isRecommended?: boolean
    readonly recommendation?: string
    readonly compatibilityTier?: string
    readonly compatibility?: {
      readonly recommended?: boolean
      readonly tier?: string
    }
  }
  if (candidate.recommended === true || candidate.isRecommended === true) return 'recommended'
  if (candidate.compatibility?.recommended === true) return 'recommended'
  if (candidate.recommendation === 'recommended') return 'recommended'
  if (candidate.compatibilityTier === 'recommended') return 'recommended'
  if (candidate.compatibility?.tier === 'recommended') return 'recommended'
  return 'compatible'
}

function getCategoryOrder(category: string): number {
  const order = [
    'device',
    'hardware',
    'module',
    'deck hardware',
    'adapter',
    'lid',
    'tipRack',
    'tubeRack',
    'wellPlate',
    'reservoir',
    'aluminumBlock',
    'labware',
    'trash',
    'other',
  ]
  const index = order.indexOf(category)
  return index === -1 ? order.length : index
}

function getTierLabel(tier: CandidateTier, copy: AppCopy): string {
  return tier === 'recommended' ? copy.library.recommended : copy.library.compatible
}

function getCategoryLabel(category: string, copy: AppCopy): string {
  return copy.library.categories[category] ?? category
}
