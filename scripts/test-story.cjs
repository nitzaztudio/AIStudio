const assert=require('node:assert/strict')
const fs=require('node:fs'),ts=require('typescript'),vm=require('node:vm')
const source=fs.readFileSync(require('node:path').join(__dirname,'../lib/story.ts'),'utf8')
const context={exports:{},crypto:require('node:crypto').webcrypto,require:name=>name==='@/lib/backend'?{BACKEND_URL:'http://localhost'}:require(name)}
vm.runInNewContext(ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS}}).outputText,context)
const {emptyStory,newStoryShot,invalidateStory,storyCounts,isWriting}=context.exports
const shot=newStoryShot(8);assert.match(shot.id,/^[a-f0-9]{32}$/);assert.equal(shot.approved,false)
const plan=emptyStory();plan.chapters=[{id:'c',title:'C',scenes:[{id:'s',duration_seconds:120,shots:[{...shot,approved:true,review_token:'old',job_id:'existing-video'}]}]}]
const edited=invalidateStory(plan)
assert.equal(edited.chapters[0].scenes[0].shots[0].approved,false)
assert.equal(edited.chapters[0].scenes[0].shots[0].review_token,null)
assert.equal(edited.chapters[0].scenes[0].shots[0].job_id,'existing-video')
assert.equal(plan.chapters[0].scenes[0].shots[0].approved,true)
const counts=storyCounts(plan);assert.equal(counts.expectedShots,15);assert.equal(counts.seconds,8)
assert.equal(isWriting({status:'queued'}),true);assert.equal(isWriting({status:'completed'}),false)
console.log('Story review invalidation, metadata preservation and long-form counts: PASS')
