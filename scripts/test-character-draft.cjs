const assert = require('node:assert/strict')
const fs = require('node:fs')
const vm = require('node:vm')
const ts = require('typescript')
const values = new Map()
const context = { exports: {}, localStorage: { getItem:key=>values.get(key)??null, setItem:(key,value)=>values.set(key,value), removeItem:key=>values.delete(key) } }
vm.createContext(context)
const code = ts.transpileModule(fs.readFileSync('lib/shortfilm-draft.ts','utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText
vm.runInContext(code,context)
const api=context.exports
const draft=api.defaultDraft()
assert.equal(draft.scenes[0].negativePrompt,'')
draft.scenes[0].negativePrompt='blurry, subtitles'
draft.projectId='project-one'
draft.scenes[0].characters=[{id:'a'.repeat(32),outfit:'Work'}]
api.saveDraft(draft)
const restored=api.loadDraft()
assert.equal(restored.projectId,'project-one')
assert.equal(restored.scenes[0].negativePrompt,'blurry, subtitles')
assert.equal(restored.scenes[0].characters[0].outfit,'Work')
values.set('h3-shortfilm-draft-v1',JSON.stringify({title:'legacy',scenes:[{type:'REF2VA',slotA:{name:'old.png'}}]}))
const legacy=api.loadDraft()
assert.equal(legacy.projectId,'')
assert.equal(legacy.scenes[0].negativePrompt,'')
assert.equal(legacy.scenes[0].characters.length,0)
assert.equal(legacy.scenes[0].refImages[0].name,'old.png')
console.log('Character draft persistence and legacy migration: PASS')
