import { test } from 'node:test'
import assert from 'node:assert/strict'
import { clauseBody } from '../src/lib/clause-text.ts'

test('preserves references when the viewer has no matching heading', () => {
  const text = '第三条所述期限顺延。'
  assert.equal(clauseBody(text, null), text)
  assert.equal(clauseBody(text, '第九条'), text)
  assert.equal(clauseBody('第三条  第三条所述期限顺延。', '第三条'), text)
  assert.equal(clauseBody('1.25 倍月租', '1'), '1.25 倍月租')
})
