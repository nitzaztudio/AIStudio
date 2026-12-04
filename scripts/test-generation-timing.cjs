const fs=require('node:fs'),vm=require('node:vm'),ts=require('typescript'),assert=require('node:assert/strict')
const source=ts.transpileModule(fs.readFileSync('lib/generation-timing.ts','utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS}}).outputText
const ctx={exports:{}};vm.runInNewContext(source,ctx)
const {historyTiming,formatElapsed}=ctx.exports
const base={created_at:'2026-11-29T00:00:00Z',updated_at:'2026-11-29T00:02:00Z',status:'DONE'}
const detailed=historyTiming({...base,timing_version:1,started_at:'2026-11-29T00:00:10Z',finished_at:'2026-11-29T00:02:00Z'})
assert.equal(detailed.queueTime,10);assert.equal(detailed.processingTime,110);assert.equal(detailed.totalTime,120)
const legacy=historyTiming(base);assert.equal(legacy.totalTime,120);assert.equal(legacy.processingTime,null);assert.equal(legacy.queueTime,null)
assert.equal(historyTiming({...base,timing_version:1,finished_at:base.updated_at,status:'CANCELLED'}).processingTime,0)
assert.equal(historyTiming({...base,timing_version:1,started_at:'2026-11-29T01:00:00Z',finished_at:base.updated_at}).processingTime,null)
assert.equal(historyTiming({...base,created_at:'bad'}).totalTime,null)
assert.equal(formatElapsed(0),'0 วินาที');assert.equal(formatElapsed(200),'3 นาที 20 วินาที');assert.equal(formatElapsed(3601),'1 ชม. 0 นาที 1 วินาที');assert.equal(formatElapsed(null),'—')
console.log('Generation timing chronology, legacy data and formatting: PASS')
