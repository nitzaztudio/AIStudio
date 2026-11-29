const assert = require('node:assert/strict')
const fs = require('node:fs')
const ts = require('typescript')
const vm = require('node:vm')
const filename = require('node:path').join(__dirname, '../lib/editor-draft.ts')
const compiled = ts.transpileModule(fs.readFileSync(filename, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText
const timelineCode = ts.transpileModule(fs.readFileSync(require('node:path').join(__dirname, '../lib/editor-timeline.ts'), 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText
const timelineContext = { exports: {}, require }
vm.runInNewContext(timelineCode, timelineContext)
const context = { exports: {}, require: name => name === './editor-timeline' ? timelineContext.exports : require(name) }
vm.runInNewContext(compiled, context)
const { mergeEditorTranscription } = context.exports
const saved = { id: 'draft', revision: 2, title: 'EP 1', language: 'th', shots: [{ path: 'videos/a.mp4', volume: 1 }], subtitles: [], subtitle_key: null }
const latest = { ...saved, revision: 3, subtitle_key: 'key', subtitle_duration: 5, subtitles: [{ start: 0, end: 1, text: 'สวัสดี' }] }
const local = { ...saved, title: 'EP renamed', master_volume: 0.5 }
const job = { result: { applied: true } }
const merged = mergeEditorTranscription(local, saved, latest, job)
assert.equal(merged.title, 'EP renamed')
assert.equal(merged.master_volume, 0.5)
assert.equal(merged.subtitles[0].text, 'สวัสดี')
assert.equal(merged.revision, 3)
assert.equal(mergeEditorTranscription({ ...local, subtitles: [{ start: 0, end: 1, text: 'user correction' }] }, saved, latest, job), null)
assert.equal(mergeEditorTranscription(local, saved, { ...latest, revision: 4 }, job), null)
const reordered = mergeEditorTranscription({ ...local, shots: [{ path: 'videos/b.mp4' }] }, saved, latest, job)
assert.equal(reordered.subtitle_key, null)
const trimmed = mergeEditorTranscription({ ...local, shots: [{ ...local.shots[0], trim_start: .5 }] }, saved, latest, job)
assert.equal(trimmed.subtitle_key, null)
assert.equal(mergeEditorTranscription({...local, fps: 60}, saved, latest, job).subtitle_key, null)
const { splitClip, removeClipRange, clipDuration } = timelineContext.exports
const shot = { path: 'videos/a.mp4', trim_start: 2, trim_end: 8, speed: 2, volume: .5, fade_in: .2, fade_out: .4 }
const pieces = splitClip(shot, 1, 10)
assert.equal(pieces.length, 2)
assert.equal(pieces[0].trim_end, 4)
assert.equal(pieces[1].trim_start, 4)
assert.equal(pieces[0].fade_out, 0)
assert.equal(pieces[1].fade_in, 0)
assert.equal(clipDuration(pieces[0], 10) + clipDuration(pieces[1], 10), 3)
assert.equal(splitClip(shot, 0, 10).length, 1)
assert.equal(splitClip(shot, 3, 10).length, 1)
const removed = removeClipRange(shot, 3, 6, 10)
assert.equal(removed[0].trim_end, 3)
assert.equal(removed[1].trim_start, 6)
assert.equal(removeClipRange(shot, 2, 8, 10).length, 0)
const duration = timelineContext.exports.timelineDuration({path:'videos/a.mp4',volume:1}, 1.01, 24)
assert.equal(duration, 25/24)
assert.equal(timelineContext.exports.fadeLevel({fade_in:10}, 1, 2), .5)
assert.equal(timelineContext.exports.fadeLevel({fade_in:10,fade_out:10}, 1, 2), .25)
console.log('Editor transcription and timeline tests passed')
