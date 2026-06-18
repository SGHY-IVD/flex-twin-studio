import type { AssetDefinition, DevicePackage, EntityTypeDefinition } from '../contracts'

export class Registry {
  readonly packages: readonly DevicePackage[]
  private readonly entityTypes = new Map<string, EntityTypeDefinition>()
  private readonly assets = new Map<string, AssetDefinition>()

  constructor(args: {
    readonly packages: readonly DevicePackage[]
    readonly entityTypes: readonly EntityTypeDefinition[]
    readonly assets: readonly AssetDefinition[]
  }) {
    this.packages = args.packages
    args.entityTypes.forEach(definition => {
      this.entityTypes.set(definition.id, definition)
    })
    args.assets.forEach(asset => {
      this.assets.set(asset.key, asset)
    })
  }

  getEntityType(id: string): EntityTypeDefinition | null {
    return this.entityTypes.get(id) ?? null
  }

  listEntityTypes(category?: string): EntityTypeDefinition[] {
    const values = Array.from(this.entityTypes.values())
    return category == null
      ? values
      : values.filter(definition => definition.category === category)
  }

  getAsset(key: string | undefined): AssetDefinition | null {
    if (key == null) return null
    return this.assets.get(key) ?? null
  }
}
