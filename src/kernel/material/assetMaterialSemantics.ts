import type { SurfaceRegionRole } from '../contracts/interaction'

export function inferSurfaceRoleFromMaterialName(materialName: string | undefined): SurfaceRegionRole | undefined {
  const normalized = normalizeMaterialName(materialName)
  if (normalized == null) return undefined
  if (normalized.includes('SCREEN')) return 'screen'
  if (normalized.includes('BUTTON')) return 'button'
  if (normalized.includes('HANDLE')) return 'handle'
  if (normalized.includes('LATCH')) return 'latch'
  if (normalized.includes('LED') || normalized.includes('INDICATOR')) return 'indicator'
  if (normalized.includes('GRIP_PAD') || normalized.includes('GRIPPER_JAW_PAD')) return 'grip-pad'
  if (normalized.includes('WELL')) return 'well'
  if (normalized.includes('PLACEMENT') || normalized.includes('TOUCH_ZONE')) return 'placement-zone'
  if (normalized.includes('STATE')) return 'state-display'
  if (normalized.startsWith('MAT_')) return 'visual'
  return 'unknown'
}

export function inferRegionIdFromMaterialName(materialName: string | undefined): string | undefined {
  const normalized = normalizeMaterialName(materialName)
  if (normalized == null) return undefined
  const interactivePrefix = 'MAT_INTERACTIVE_'
  const statePrefix = 'MAT_STATE_'
  if (normalized.startsWith(interactivePrefix)) return normalized.slice(interactivePrefix.length).toLowerCase()
  if (normalized.startsWith(statePrefix)) return normalized.slice(statePrefix.length).toLowerCase()
  if (normalized.startsWith('MAT_')) return normalized.slice(4).toLowerCase()
  return normalized.toLowerCase()
}

function normalizeMaterialName(materialName: string | undefined): string | undefined {
  return materialName == null || materialName === '' ? undefined : materialName.toUpperCase()
}
