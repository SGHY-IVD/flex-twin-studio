export type Locale = 'zh' | 'en'

export interface AppCopy {
  readonly appSubtitle: string
  readonly viewportUnavailable: string
  readonly immersiveLab: string
  readonly modes: Record<'inspect' | 'consumable-setup' | 'hardware-setup', string>
  readonly stats: {
    readonly entities: string
    readonly issues: string
    readonly status: string
  }
  readonly actions: {
    readonly remove: string
  }
  readonly inspector: {
    readonly entity: string
    readonly anchor: string
    readonly mode: string
    readonly id: string
    readonly type: string
    readonly state: string
    readonly target: string
    readonly stack: string
    readonly empty: string
    readonly enabled: string
    readonly disabled: string
    readonly occupied: string
  }
  readonly library: {
    readonly search: string
    readonly searchPlaceholder: string
    readonly placementLocked: string
    readonly noCompatibleItems: string
    readonly occupiedAnchor: string
    readonly placementLibrary: string
    readonly replaceLibrary: string
    readonly recommended: string
    readonly compatible: string
    readonly noPlacementMatch: string
    readonly noReplacementMatch: string
    readonly noCompatibleItem: string
    readonly show: string
    readonly hide: string
    readonly replacePrefix: string
    readonly categories: Record<string, string>
  }
  readonly hints: {
    readonly default: string
  }
}

type OfficialTermKey =
  | 'deckHardware'
  | 'labware'
  | 'module'
  | 'modules'
  | 'status'
  | 'enabled'
  | 'disabled'
  | 'configured'
  | 'notConfigured'
  | 'recommended'
  | 'placement'
  | 'remove'
  | 'view'
  | 'hardware'
  | 'adapter'
  | 'lid'
  | 'tipRack'
  | 'tubeRack'
  | 'wellPlate'
  | 'reservoir'
  | 'aluminumBlock'

interface OfficialTermSource {
  readonly en: string
  readonly zh: string
  readonly source: {
    readonly en: string
    readonly zh: string
  }
}

// Runtime stays self-contained, but each shared setup term is tied to an Opentrons
// localization key so future syncs do not drift into ad hoc translation.
export const OFFICIAL_I18N_TERMS: Record<OfficialTermKey, OfficialTermSource> = {
  deckHardware: {
    en: 'Deck hardware',
    zh: '甲板硬件',
    source: {
      en: 'app/src/assets/localization/en/protocol_setup.json#deck_hardware',
      zh: 'app/src/assets/localization/zh/protocol_setup.json#deck_hardware',
    },
  },
  labware: {
    en: 'Labware',
    zh: '耗材',
    source: {
      en: 'app/src/assets/localization/en/protocol_setup.json#labware',
      zh: 'app/src/assets/localization/zh/protocol_setup.json#labware',
    },
  },
  module: {
    en: 'Module',
    zh: '模块',
    source: {
      en: 'app/src/assets/localization/en/protocol_setup.json#module',
      zh: 'app/src/assets/localization/zh/protocol_setup.json#module',
    },
  },
  modules: {
    en: 'Modules',
    zh: '模块',
    source: {
      en: 'app/src/assets/localization/en/protocol_setup.json#modules',
      zh: 'app/src/assets/localization/zh/protocol_setup.json#modules',
    },
  },
  status: {
    en: 'Status',
    zh: '状态',
    source: {
      en: 'app/src/assets/localization/en/protocol_setup.json#status',
      zh: 'app/src/assets/localization/zh/protocol_setup.json#status',
    },
  },
  enabled: {
    en: 'Enabled',
    zh: '已启用',
    source: {
      en: 'app/src/assets/localization/en/protocol_setup.json#enabled',
      zh: 'app/src/assets/localization/zh/protocol_setup.json#enabled',
    },
  },
  disabled: {
    en: 'Disabled',
    zh: '禁用',
    source: {
      en: 'app/src/assets/localization/en/protocol_setup.json#disabled',
      zh: 'app/src/assets/localization/zh/protocol_setup.json#disabled',
    },
  },
  configured: {
    en: 'configured',
    zh: '已配置',
    source: {
      en: 'app/src/assets/localization/en/protocol_setup.json#configured',
      zh: 'app/src/assets/localization/zh/protocol_setup.json#configured',
    },
  },
  notConfigured: {
    en: 'not configured',
    zh: '未配置',
    source: {
      en: 'app/src/assets/localization/en/protocol_setup.json#not_configured',
      zh: 'app/src/assets/localization/zh/protocol_setup.json#not_configured',
    },
  },
  recommended: {
    en: 'Recommended',
    zh: '推荐',
    source: {
      en: 'app/src/assets/localization/en/protocol_setup.json#recommended',
      zh: 'app/src/assets/localization/zh/protocol_setup.json#recommended',
    },
  },
  placement: {
    en: 'Placement',
    zh: '放置',
    source: {
      en: 'app/src/assets/localization/en/protocol_setup.json#placement',
      zh: 'app/src/assets/localization/zh/protocol_setup.json#placement',
    },
  },
  remove: {
    en: 'Remove',
    zh: '移除',
    source: {
      en: 'protocol-designer/src/assets/localization/en/onboarding.json#remove',
      zh: 'project-defined: App zh uses this term in multiple longer strings but has no bare remove key',
    },
  },
  view: {
    en: 'View',
    zh: '查看',
    source: {
      en: 'app/src/assets/localization/en/device_details.json#view',
      zh: 'app/src/assets/localization/zh/device_details.json#view',
    },
  },
  hardware: {
    en: 'Hardware',
    zh: '硬件',
    source: {
      en: 'project-defined: title-case display of app protocol_details hardware',
      zh: 'app/src/assets/localization/zh/protocol_details.json#hardware',
    },
  },
  adapter: {
    en: 'Adapters',
    zh: '适配器',
    source: {
      en: 'protocol-designer/src/assets/localization/en/starting_deck_state.json#adapter',
      zh: 'project-defined: App zh uses 适配器 in longer placement strings but has no plural category key',
    },
  },
  lid: {
    en: 'Lids',
    zh: '盖子',
    source: {
      en: 'protocol-designer/src/assets/localization/en/starting_deck_state.json#lid',
      zh: 'project-defined: App zh uses 盖子 in command strings but has no plural category key',
    },
  },
  tipRack: {
    en: 'Tip racks',
    zh: '吸头盒',
    source: {
      en: 'protocol-designer/src/assets/localization/en/starting_deck_state.json#tipRack',
      zh: 'app/src/assets/localization/zh/labware_position_check.json#tip_rack',
    },
  },
  tubeRack: {
    en: 'Tube racks',
    zh: '试管架',
    source: {
      en: 'app/src/assets/localization/en/quick_transfer.json#tubeRack',
      zh: 'app/src/assets/localization/zh/quick_transfer.json#tubeRack',
    },
  },
  wellPlate: {
    en: 'Well plates',
    zh: '孔板',
    source: {
      en: 'app/src/assets/localization/en/quick_transfer.json#wellPlate',
      zh: 'app/src/assets/localization/zh/quick_transfer.json#wellPlate',
    },
  },
  reservoir: {
    en: 'Reservoirs',
    zh: '储液槽',
    source: {
      en: 'protocol-designer/src/assets/localization/en/starting_deck_state.json#reservoir',
      zh: 'app/src/assets/localization/zh/quick_transfer.json#reservoir',
    },
  },
  aluminumBlock: {
    en: 'Aluminum blocks',
    zh: '铝块',
    source: {
      en: 'protocol-designer/src/assets/localization/en/starting_deck_state.json#aluminumBlock',
      zh: 'project-defined: no direct Opentrons App zh category key found',
    },
  },
}

const official = (key: OfficialTermKey, locale: Locale): string => OFFICIAL_I18N_TERMS[key][locale]

export const APP_COPY: Record<Locale, AppCopy> = {
  en: {
    appSubtitle: 'Static Configuration Workbench',
    viewportUnavailable: 'The 3D view could not start. Check that WebGL 2 and graphics acceleration are available.',
    immersiveLab: 'Enter Flex Lab',
    modes: {
      inspect: official('view', 'en'),
      'consumable-setup': official('labware', 'en'),
      'hardware-setup': official('deckHardware', 'en'),
    },
    stats: {
      entities: 'entities',
      issues: 'issues',
      status: official('status', 'en').toLowerCase(),
    },
    actions: {
      remove: official('remove', 'en'),
    },
    inspector: {
      entity: 'Entity',
      anchor: 'Anchor',
      mode: 'Mode',
      id: 'ID',
      type: 'Type',
      state: 'State',
      target: 'Target',
      stack: 'Stack',
      empty: 'empty',
      enabled: official('enabled', 'en').toLowerCase(),
      disabled: official('disabled', 'en').toLowerCase(),
      occupied: 'occupied',
    },
    library: {
      search: 'Search',
      searchPlaceholder: 'Filter library',
      placementLocked: 'Placement Locked',
      noCompatibleItems: 'No Compatible Items',
      occupiedAnchor: 'Occupied anchor',
      placementLibrary: `${official('placement', 'en')} Library`,
      replaceLibrary: 'Replace Library',
      recommended: official('recommended', 'en'),
      compatible: 'Compatible',
      noPlacementMatch: 'No placement item matches this filter.',
      noReplacementMatch: 'No replacement item matches this filter.',
      noCompatibleItem: 'No compatible item is available.',
      show: 'Show',
      hide: 'Hide',
      replacePrefix: 'replace',
      categories: {
        'deck hardware': official('deckHardware', 'en'),
        adapter: official('adapter', 'en'),
        lid: official('lid', 'en'),
        tipRack: official('tipRack', 'en'),
        tubeRack: official('tubeRack', 'en'),
        wellPlate: official('wellPlate', 'en'),
        reservoir: official('reservoir', 'en'),
        aluminumBlock: official('aluminumBlock', 'en'),
        trash: 'Trash',
        module: official('modules', 'en'),
        hardware: official('hardware', 'en'),
        other: 'Other',
      },
    },
    hints: {
      default: 'Drag to rotate. Shift-drag to pan. Wheel to zoom. Select deck slots or hardware mounts to configure.',
    },
  },
  zh: {
    appSubtitle: '静态配置工作台',
    viewportUnavailable: '三维视图启动失败。请检查浏览器是否支持 WebGL 2，并已开启图形加速。',
    immersiveLab: '进入虚拟实验室',
    modes: {
      inspect: official('view', 'zh'),
      'consumable-setup': official('labware', 'zh'),
      'hardware-setup': official('deckHardware', 'zh'),
    },
    stats: {
      entities: '实体',
      issues: '问题',
      status: official('status', 'zh'),
    },
    actions: {
      remove: official('remove', 'zh'),
    },
    inspector: {
      entity: '实体',
      anchor: '锚点',
      mode: '模式',
      id: 'ID',
      type: '类型',
      state: official('status', 'zh'),
      target: '目标',
      stack: '堆叠',
      empty: '空',
      enabled: official('enabled', 'zh'),
      disabled: official('disabled', 'zh'),
      occupied: '已占用',
    },
    library: {
      search: '搜索',
      searchPlaceholder: '筛选库项目',
      placementLocked: '放置已锁定',
      noCompatibleItems: '无兼容项目',
      occupiedAnchor: '已占用锚点',
      placementLibrary: `${official('placement', 'zh')}库`,
      replaceLibrary: '替换库',
      recommended: official('recommended', 'zh'),
      compatible: '兼容',
      noPlacementMatch: '没有匹配的可放置项目。',
      noReplacementMatch: '没有匹配的可替换项目。',
      noCompatibleItem: '当前没有兼容项目。',
      show: '展开',
      hide: '收起',
      replacePrefix: '替换',
      categories: {
        'deck hardware': official('deckHardware', 'zh'),
        adapter: official('adapter', 'zh'),
        lid: official('lid', 'zh'),
        tipRack: official('tipRack', 'zh'),
        tubeRack: official('tubeRack', 'zh'),
        wellPlate: official('wellPlate', 'zh'),
        reservoir: official('reservoir', 'zh'),
        aluminumBlock: official('aluminumBlock', 'zh'),
        trash: '废液/垃圾',
        module: official('modules', 'zh'),
        hardware: official('hardware', 'zh'),
        other: '其他',
      },
    },
    hints: {
      default: '拖拽旋转，Shift + 拖拽平移，滚轮缩放。点击甲板或硬件安装位进行配置。',
    },
  },
}
