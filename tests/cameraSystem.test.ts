import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import {
  DEFAULT_CAMERA_PRESETS,
  SemanticCameraDirector,
  createCameraIntent,
  createFrame,
  type CameraFrame,
} from '../src/kernel'
import type { Vector3 } from '../src/kernel'

test('operator overview is front-biased and elevated', () => {
  const transition = new SemanticCameraDirector().resolve(
    createCameraIntent({
      source: 'system-default',
      presetId: 'operator-overview',
      target: { kind: 'device-reference', referenceId: 'deck-workspace-center' },
      priority: 'idle-overview',
    })
  )

  assert.equal(transition.accepted, true)
  assert.equal(transition.frame.frame, 'device-mm')
  assert.equal(transition.frame.position.y < transition.frame.target.y, true)
  assert.equal(transition.frame.position.z > transition.frame.target.z, true)
  assertFiniteFrame(transition.frame)
})

test('deck configuration is more top-readable than operator overview', () => {
  const operatorFrame = createFrame(DEFAULT_CAMERA_PRESETS['operator-overview'], { x: 0, y: 0, z: 0 })
  const deckFrame = createFrame(DEFAULT_CAMERA_PRESETS['deck-configuration'], { x: 0, y: 0, z: 0 })

  assert.equal(elevationDeg(deckFrame) > elevationDeg(operatorFrame), true)
  assert.equal(deckFrame.constraints.preventInsideModel, true)
  assert.equal(deckFrame.constraints.allowUndersideView, false)
})

test('inspect labware moves closer without disabling product protections', () => {
  const overviewFrame = createFrame(DEFAULT_CAMERA_PRESETS['operator-overview'], { x: 0, y: 0, z: 0 })
  const labwareFrame = createFrame(DEFAULT_CAMERA_PRESETS['inspect-labware'], { x: 0, y: 0, z: 0 })

  assert.equal(distance(labwareFrame.position, labwareFrame.target) < distance(overviewFrame.position, overviewFrame.target), true)
  assert.equal(labwareFrame.constraints.preventInsideModel, true)
  assert.equal(labwareFrame.constraints.allowUndersideView, false)
})

test('debug free preset is explicitly unrestricted', () => {
  const debugFrame = createFrame(DEFAULT_CAMERA_PRESETS['debug-free'], { x: 0, y: 0, z: 0 })

  assert.equal(debugFrame.constraints.preventInsideModel, false)
  assert.equal(debugFrame.constraints.allowUndersideView, true)
  assert.equal(debugFrame.feel.blendCurve, 'cut')
  assert.equal(debugFrame.feel.blendDurationMs, 0)
})

test('camera director chooses higher priority before newer timestamp', () => {
  const director = new SemanticCameraDirector()
  const chosen = director.choose([
    createCameraIntent({
      id: 'new-low',
      source: 'system-default',
      presetId: 'operator-overview',
      target: { kind: 'device-reference', referenceId: 'deck-center' },
      priority: 'idle-overview',
      createdAtMs: 20,
    }),
    createCameraIntent({
      id: 'old-high',
      source: 'interaction-selection',
      presetId: 'inspect-labware',
      target: { kind: 'selection' },
      priority: 'selection-inspect',
      createdAtMs: 10,
    }),
  ])

  assert.equal(chosen?.id, 'old-high')
})

test('camera director chooses newest intent within same priority', () => {
  const director = new SemanticCameraDirector()
  const chosen = director.choose([
    createCameraIntent({
      id: 'older',
      source: 'interaction-selection',
      presetId: 'inspect-labware',
      target: { kind: 'selection' },
      priority: 'selection-inspect',
      createdAtMs: 10,
    }),
    createCameraIntent({
      id: 'newer',
      source: 'interaction-selection',
      presetId: 'inspect-module',
      target: { kind: 'selection' },
      priority: 'selection-inspect',
      createdAtMs: 20,
    }),
  ])

  assert.equal(chosen?.id, 'newer')
})

test('manual override blocks lower-priority automatic intents', () => {
  const transition = new SemanticCameraDirector().resolve(
    createCameraIntent({
      source: 'interaction-selection',
      presetId: 'inspect-labware',
      target: { kind: 'selection', fallbackPoint: { x: 1, y: 2, z: 3 } },
      priority: 'selection-inspect',
    }),
    {},
    { manualOverride: { active: true, reason: 'user-orbit' } }
  )

  assert.equal(transition.accepted, false)
  assert.equal(transition.reason, 'manual-override-active')
  assert.equal(transition.durationMs, 0)
})

test('manual override allows explicit bypass intents', () => {
  const transition = new SemanticCameraDirector().resolve(
    createCameraIntent({
      source: 'modal-focus',
      presetId: 'screen-focus',
      target: { kind: 'device-reference', referenceId: 'screen-center' },
      priority: 'modal-focus',
      allowDuringManualOverride: true,
    }),
    {},
    { manualOverride: { active: true, reason: 'user-orbit' } }
  )

  assert.equal(transition.accepted, true)
  assert.equal(transition.frame.presetId, 'screen-focus')
})

test('entity anchor targets resolve from semantic anchor context', () => {
  const director = new SemanticCameraDirector()
  const anchor = { x: 42, y: 24, z: 12 }
  const transition = director.resolve(
    createCameraIntent({
      source: 'action-cue',
      presetId: 'follow-tool',
      target: { kind: 'entity-anchor', entityId: 'pipette-left', anchorId: 'NOZZLE_A1_ANCHOR' },
      priority: 'active-action-follow',
    }),
    { entityAnchors: { 'pipette-left': { NOZZLE_A1_ANCHOR: anchor } } }
  )

  assert.equal(transition.target.resolved, true)
  assert.deepEqual(transition.frame.target, anchor)
})

test('unresolved targets fall back to deck workspace center', () => {
  const transition = new SemanticCameraDirector().resolve(
    createCameraIntent({
      source: 'interaction-selection',
      presetId: 'inspect-well',
      target: { kind: 'selection' },
      priority: 'selection-inspect',
    })
  )

  assert.equal(transition.target.resolved, false)
  assert.deepEqual(transition.frame.target, { x: 209.55, y: 153.5, z: 105 })
})

test('all default camera presets produce finite frames', () => {
  Object.values(DEFAULT_CAMERA_PRESETS).forEach(preset => {
    const frame = createFrame(preset, { x: 12, y: 34, z: 56 })
    assertFiniteFrame(frame)
    assert.equal(frame.presetId, preset.id)
  })
})

test('camera kernel remains renderer-engine agnostic', () => {
  const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
  const files = listFiles(path.join(repoRoot, 'src', 'kernel', 'camera')).filter(file => file.endsWith('.ts'))

  files.forEach(file => {
    const source = fs.readFileSync(file, 'utf8')
    assert.equal(/from ['"][^'"]*(three|runtime\/three|runtime\\three)/i.test(source), false, relative(repoRoot, file))
    assert.equal(/\b(THREE\.|PerspectiveCamera|OrbitControls|WebGLRenderer|HTMLCanvasElement)\b/.test(source), false, relative(repoRoot, file))
  })
})

function assertFiniteFrame(frame: CameraFrame): void {
  ;[frame.position, frame.target].forEach(vector => {
    assert.equal(Number.isFinite(vector.x), true)
    assert.equal(Number.isFinite(vector.y), true)
    assert.equal(Number.isFinite(vector.z), true)
  })
  assert.equal(Number.isFinite(frame.fovDeg), true)
  assert.equal(Number.isFinite(frame.nearMm), true)
  assert.equal(Number.isFinite(frame.farMm), true)
}

function elevationDeg(frame: CameraFrame): number {
  const offset = subtract(frame.position, frame.target)
  const horizontal = Math.sqrt(offset.x * offset.x + offset.y * offset.y)
  return (Math.atan2(offset.z, horizontal) * 180) / Math.PI
}

function distance(a: Vector3, b: Vector3): number {
  const offset = subtract(a, b)
  return Math.sqrt(offset.x * offset.x + offset.y * offset.y + offset.z * offset.z)
}

function subtract(a: Vector3, b: Vector3): Vector3 {
  return {
    x: a.x - b.x,
    y: a.y - b.y,
    z: a.z - b.z,
  }
}

function listFiles(directory: string): string[] {
  return fs.readdirSync(directory, { withFileTypes: true }).flatMap(entry => {
    const fullPath = path.join(directory, entry.name)
    if (entry.isDirectory()) return listFiles(fullPath)
    return entry.isFile() ? [fullPath] : []
  })
}

function relative(repoRoot: string, file: string): string {
  return path.relative(repoRoot, file).replace(/\\/g, '/')
}

function test(name: string, run: () => void): void {
  try {
    run()
    console.log(`PASS ${name}`)
  } catch (error) {
    console.error(`FAIL ${name}`)
    console.error(error instanceof Error ? error.stack : error)
    process.exitCode = 1
  }
}