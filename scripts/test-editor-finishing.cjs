const fs=require('node:fs'),vm=require('node:vm'),ts=require('typescript'),assert=require('node:assert/strict')
const context={exports:{}};vm.runInNewContext(ts.transpileModule(fs.readFileSync('lib/editor-finishing.ts','utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS}}).outputText,context)
const {stepFrame,fitTimelineZoom,waveformSamples,EXPORT_PRESETS}=context.exports
assert.equal(stepFrame(1,1,30,10),31/30)
assert.equal(stepFrame(1,-1,30,10),29/30)
assert.equal(stepFrame(0,-1,30,10),0)
assert.ok(stepFrame(10,1,30,10)<=10)
assert.ok(fitTimelineZoom(1000,600)*602<=1000)
const wave={duration:4,peaks:[.1,.2,.6,1],has_audio:true}
assert.equal(waveformSamples(wave,{trim_start:2,trim_end:4,speed:1},2,false,2).join(','),'.6,1'.replace('.6','0.6'))
assert.equal(waveformSamples(wave,{trim_start:2,trim_end:4,speed:2},1,false,2).join(','),'0.6,1')
assert.equal(waveformSamples(wave,{trim_start:2,trim_end:4,speed:1},4,true,4).join(','),'0.6,1,0.6,1')
assert.equal(EXPORT_PRESETS.find(p=>p.id==='vertical').output_resolution,'1080p')
console.log('PASS frame bounds, fit zoom, waveform trim/speed/loop, export presets')
