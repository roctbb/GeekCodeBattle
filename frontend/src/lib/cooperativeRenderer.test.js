import { afterEach, expect, it, vi } from 'vitest'
import { createCooperativeRenderer } from './cooperativeRenderer'

afterEach(() => vi.restoreAllMocks())

it('animates idle barrels using visual time without changing the combat snapshot', () => {
  const context = new Proxy({ measureText: text => ({ width: text.length * 5 }) }, {
    get(target, key) { return target[key] ??= vi.fn() },
  })
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(context)
  const canvas = document.createElement('canvas')
  const renderer = createCooperativeRenderer(canvas)
  const world = { time: 12, phase: 'intermission', cols: 5, rows: 4, base: [3, 2], base_cells: [[3, 2]],
    paths: [[[0, 1], [1, 1], [2, 1]]], enemies: [], effects: [], projectiles: [],
    towers: [{ id: 'one', owner_id: 'p', x: 1, y: 2, type: 'rapid', level: 1, angle: .4, damage: 200 }] }
  const before = structuredClone(world)
  renderer.resize(500, world)
  renderer.draw(world, { ambientTime: 1 })
  const first = context.rotate.mock.calls.at(-1)[0]
  renderer.draw(world, { ambientTime: 1.1 })
  expect(context.rotate.mock.calls.at(-1)[0]).toBeGreaterThan(first)
  expect(world).toEqual(before)
  renderer.draw(world, { ambientTime: 2, effects: false })
  expect(context.rotate.mock.calls.at(-1)[0]).toBe(.4)
  expect(world).toEqual(before)
})
