import { Registry } from '../../kernel'
import { FLEX_ASSETS, FLEX_DEVICE_PACKAGE, FLEX_ENTITY_TYPES } from './flexDefinitions'

export const flexRegistry = new Registry({
  packages: [FLEX_DEVICE_PACKAGE],
  entityTypes: FLEX_ENTITY_TYPES,
  assets: FLEX_ASSETS,
})
