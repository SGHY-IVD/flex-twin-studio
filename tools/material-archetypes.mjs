import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

export const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
export const materialArchetypesPath = path.join(repoRoot, 'assets', 'material-archetypes', 'flex-material-archetypes.json')

export function readMaterialArchetypes() {
  return JSON.parse(fs.readFileSync(materialArchetypesPath, 'utf8'))
}

export function listMaterialSlots() {
  return Array.from(new Set(
    readMaterialArchetypes().archetypes.flatMap(archetype => archetype.slots)
  )).sort()
}

export function findMaterialArchetype(id) {
  return readMaterialArchetypes().archetypes.find(archetype => archetype.id === id) ?? null
}

export function materialSlotSet() {
  return new Set(listMaterialSlots())
}
