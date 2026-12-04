const fs=require('node:fs'),vm=require('node:vm'),ts=require('typescript'),assert=require('node:assert/strict')
function load(file,deps={}){
 const source=ts.transpileModule(fs.readFileSync(file,'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText
 const context={exports:{},require:n=>{if(deps[n])return deps[n];throw Error(n)},crypto:require('node:crypto').webcrypto}
 vm.runInNewContext(source,context);return context.exports
}
const timing=load('lib/editor-timeline.ts')
const layers=load('lib/editor-layers.ts',{'./editor-timeline':timing})
const text=layers.newTextLayer(2,10)
assert.equal(text.start,2);assert.equal(text.end,7);assert.equal(text.kind,'text')
const video=layers.newVideoLayer('videos/a.mp4','PiP',2,10,3)
assert.equal(video.volume,0);assert.equal(video.end,5)
assert.equal(layers.layerEnd({...video,trim_start:1,speed:2},3,10),3)
assert.equal(layers.layerEnd(text,0,4),4)
const shifted=layers.moveLayer(text,5);assert.equal(shifted.start,5);assert.equal(shifted.end,10);assert.equal(text.start,2)
const pos=layers.positionLayer(video,2,-1);assert.equal(pos.x,1-video.width);assert.equal(pos.y,0)
const end=layers.newTextLayer(10,10);assert.ok(end.end>end.start);assert.ok(end.end<=10)
console.log('Layer defaults, timing, trim/speed, frame bounds and immutable edits: PASS')
