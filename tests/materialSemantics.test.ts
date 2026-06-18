import assert from 'node:assert/strict'
import {
  inferRegionIdFromMaterialName,
  inferSurfaceRoleFromMaterialName,
} from '../src/kernel'

const expectations = [
  ['MAT_INTERACTIVE_SCREEN', 'screen', 'screen'],
  ['MAT_INTERACTIVE_BUTTON_START', 'button', 'button_start'],
  ['MAT_INTERACTIVE_GRIP_PAD', 'grip-pad', 'grip_pad'],
  ['MAT_INTERACTIVE_PLACEMENT_ZONE', 'placement-zone', 'placement_zone'],
  ['MAT_STATE_LED', 'indicator', 'led'],
  ['MAT_STATE_SCREEN_CONTENT', 'screen', 'screen_content'],
  ['MAT_BODY_WHITE', 'visual', 'body_white'],
] as const

expectations.forEach(([materialName, role, regionId]) => {
  assert.equal(inferSurfaceRoleFromMaterialName(materialName), role)
  assert.equal(inferRegionIdFromMaterialName(materialName), regionId)
})

assert.equal(inferSurfaceRoleFromMaterialName(undefined), undefined)
assert.equal(inferRegionIdFromMaterialName(undefined), undefined)
assert.equal(inferSurfaceRoleFromMaterialName('custom_unknown'), 'unknown')
assert.equal(inferRegionIdFromMaterialName('custom_unknown'), 'custom_unknown')

console.log('PASS material semantics inference')
