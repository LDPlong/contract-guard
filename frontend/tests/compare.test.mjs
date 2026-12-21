import { test } from 'node:test'
import assert from 'node:assert/strict'
import { compareClauses, confirmPair } from '../src/lib/compare.ts'
const doc = (...texts) => texts.map((text,i) => ({text, id:String(i), seq:i}))
test('renumber, negatives, fees and removal stay visible',()=>{
  const rows=compareClauses(doc('第一条 费用由甲方支付','押金不退','房租3200元'),doc('押金退','第二条 费用由甲方支付','管理费每月180元'))
  assert.equal(rows.find(r=>r.left[0]==='0').state,'位置变化')
  assert.ok(rows.some(r=>r.right[0]==='0' && r.state!=='未变'))
  assert.ok(rows.some(r=>r.state==='仅修改稿有'))
  assert.ok(rows.some(r=>r.state==='仅原稿有'))
})
test('ambiguous duplicates and split clauses need checking',()=>{
  const rows=compareClauses(doc('赔偿事项','赔偿事项','押金退还期限另行书面约定'),doc('赔偿事项','押金退还期限','另行书面约定'))
  assert.ok(rows.every(r=>r.state==='待核对'))
  assert.equal(rows.flatMap(r=>r.left).length,3)
  assert.equal(rows.flatMap(r=>r.right).length,3)
})
test('manual split keeps other rows intact and rejects conflicts',()=>{
  const rows=compareClauses(doc('租金押金','维护保养'),doc('租金','押金','维护保养'))
  const changed=confirmPair(rows,['0'],['0','1'])
  assert.deepEqual(changed[0].right,['0','1'])
  assert.equal(changed.length,2)
  assert.throws(()=>confirmPair(changed,['0'],['2']))
  assert.deepEqual(rows.flatMap(r=>r.left),['0','1'])
})
