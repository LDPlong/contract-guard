import {test} from 'node:test'
import assert from 'node:assert/strict'
import {inScope,noteKey, saveNotes, readNotes, forgetDocument} from '../src/lib/noteKeys.ts'
const key = noteKey('s','d','r','k','c')
test('session / document / review isolation',()=>{
  assert.notEqual(key,noteKey('s','d','r2','k','c'))
  assert.notEqual(key,noteKey('x','d','r','k','c'))
  const map = new Map()
  const storage = {getItem:k=>map.get(k),setItem:(k,v)=>map.set(k,v)}
  assert.ok(saveNotes(storage,'s',{[key]:true}))
  assert.equal(readNotes(storage,'s')[key],true)
  assert.deepEqual(readNotes(storage,'x'),{})
  assert.deepEqual(forgetDocument({[key]:true},'s','d'),{})
})
test('storage restrictions are recoverable',()=>{
  assert.deepEqual(readNotes(null,'s'),{})
  assert.equal(saveNotes(null,'s',{}),false)
})
test('loading, review and global note scopes are distinct',()=>{
  assert.equal(inScope(key,'s',null),true)
  assert.equal(inScope(key,'s',[]),false)
  assert.equal(inScope(key,'s',[{doc:'d',review:'r2'}]),false)
  assert.equal(inScope(key,'s',[{doc:'z',review:'r'},{doc:'d',review:'r'}]),true)
  assert.equal(inScope(key,'s',[{doc:'z',review:'r'}]),false)
})
