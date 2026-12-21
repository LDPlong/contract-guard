import {test} from 'node:test'
import assert from 'node:assert/strict'
import { maskText } from '../src/lib/privacy.ts'
test('intersecting redactions hide entire values',()=>{
  assert.equal(maskText('联系电话13812345678。',['13812345678','联系电话1']),'【已遮盖】。')
  assert.equal(maskText('张三张三',['张三','三张']),'【已遮盖】')
})
