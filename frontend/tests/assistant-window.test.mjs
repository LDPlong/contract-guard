import { test } from 'node:test'
import assert from 'node:assert/strict'
import { fitWindow, resizeWindow } from '../src/lib/assistant-window.ts'

const desktop = { x: 0, y: 0, width: 1440, height: 900 }

test('drag stays in view and expanding preserves the previous window', () => {
  const saved = fitWindow(desktop, { x: -300, y: 999, width: 460, height: 500 }, false)
  assert.deepEqual(saved, { x: 16, y: 384, width: 460, height: 500 })
  assert.ok(fitWindow(desktop, saved, true).width > saved.width)
  assert.deepEqual(fitWindow(desktop, saved, false), saved)
})

test('resizing keeps the opposite corner anchored at both limits', () => {
  const start = fitWindow(desktop, null, false)
  const small = resizeWindow(start, desktop, 999, 999)
  assert.deepEqual(small, { x: 1094, y: 464, width: 330, height: 420 })
  assert.deepEqual(resizeWindow(small, desktop, -2000, -2000), {
    x: 16, y: 16, width: 1408, height: 868,
  })
})

test('phone keyboard and viewport offset keep the window controls on screen', () => {
  const saved = fitWindow(desktop, null, false)
  const phone = { x: 0, y: 100, width: 320, height: 310 }
  for (const expanded of [false, true]) {
    assert.deepEqual(fitWindow(phone, saved, expanded), { x: 8, y: 108, width: 304, height: 294 })
  }
})
