const assert = require('node:assert/strict')
const fs = require('node:fs')
const ts = require('typescript')
const vm = require('node:vm')
const source = fs.readFileSync(require('node:path').join(__dirname, '../lib/editor-playback.ts'), 'utf8')
const compiled = ts.transpileModule(source, {compilerOptions:{module:ts.ModuleKind.CommonJS}}).outputText
const context = {exports:{}}
vm.runInNewContext(compiled, context)
const {playbackPosition, needsPlaybackSeek, playbackPadding} = context.exports
assert.equal(typeof playbackPosition, 'function', 'preview needs a media-driven clock')
const clip = {start:5, duration:3, sourceStart:2, sourceEnd:8, speed:2}
assert.equal(playbackPosition(clip, {currentTime:4, readyState:4, seeking:false, paused:false, ended:false}), 6)
// A buffered/stalled decoder must freeze the timeline, never skip footage to catch a wall clock.
assert.equal(playbackPosition(clip, {currentTime:4, readyState:1, seeking:false, paused:false, ended:false}), null)
assert.equal(playbackPosition(clip, {currentTime:4, readyState:4, seeking:true, paused:false, ended:false}), null)
assert.equal(playbackPosition(clip, {currentTime:4, readyState:4, seeking:false, paused:true, ended:false}), null)
assert.equal(playbackPosition(clip, {currentTime:8, readyState:4, seeking:false, paused:true, ended:true}), 8)
const stamp = {clip:'clip-1',revision:1,path:'a.mp4',sourceStart:0,sourceEnd:2}
assert.equal(needsPlaybackSeek(stamp,stamp,1,2), false, 'normal playback must not repeatedly seek a lagging decoder')
assert.equal(needsPlaybackSeek(stamp,{...stamp,revision:2},1,2), true, 'manual scrubbing must seek')
assert.equal(needsPlaybackSeek(stamp,{...stamp,clip:'clip-2',sourceStart:2,sourceEnd:4},2.2,2), false, 'continuous split clips should keep playing despite UI latency')
assert.equal(needsPlaybackSeek(stamp,{...stamp,clip:'clip-2',sourceStart:2.04,sourceEnd:4},2,2.04), true, 'a small removed range must be skipped')
assert.equal(needsPlaybackSeek(stamp,{...stamp,clip:'clip-2',sourceStart:5,sourceEnd:8},2,5), true)
assert.equal(needsPlaybackSeek(null,stamp,0,2), true)
const padded={start:0,duration:25/24,sourceStart:0,sourceEnd:1.01,speed:1}
assert.ok(Math.abs(playbackPadding(padded)-(25/24-1.01))<1e-10)
assert.equal(playbackPosition(padded,{currentTime:1.01,readyState:4,seeking:false,paused:true,ended:true}),1.01,'rounding remainder must be held, not skipped')
console.log('Editor playback clock and seek regression checks passed')
