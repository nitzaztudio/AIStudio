const fs=require('node:fs'),vm=require('node:vm'),ts=require('typescript'),assert=require('node:assert/strict')
const compile=f=>ts.transpileModule(fs.readFileSync(f,'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText
const helper={exports:{}};vm.runInNewContext(compile('lib/generation-timing.ts'),helper)
let saved=null
const prisma={generation:{findUnique:async()=>saved,upsert:async args=>{saved=saved?{...saved,...args.update}:{...args.create};return saved}}}
const route={exports:{},require:name=>{
 if(name==='next/server')return {NextResponse:{json:(body,options)=>({body,status:options?.status??200})}}
 if(name==='@/lib/prisma')return {prisma}
 if(name==='@/lib/generation-timing')return helper.exports
 throw Error(name)
}}
vm.runInNewContext(compile('app/api/history/route.ts'),route)
async function main(){
 const legacy={id:'fixture',prompt:'scene',type:'T2V',resolution:'0.1 MP',steps:6,seed:1,status:'DONE',created_at:'2026-11-29T00:00:00Z',updated_at:'2026-11-29T00:01:30Z',duration:5}
 const precise={...legacy,timing_version:1,started_at:'2026-11-29T00:00:10Z',finished_at:'2026-11-29T00:00:40Z'}
 let result=await route.exports.POST({json:async()=>precise});assert.equal(result.status,200)
 assert.equal(saved.queueTime,10);assert.equal(saved.processingTime,30);assert.equal(saved.totalTime,40)
 const completed=saved.completedAt.getTime()
 result=await route.exports.POST({json:async()=>legacy});assert.equal(result.status,200)
 assert.equal(saved.generationTime,40);assert.equal(saved.totalTime,40);assert.equal(saved.completedAt.getTime(),completed)
 saved=null;await route.exports.POST({json:async()=>legacy});assert.equal(saved.generationTime,90);assert.equal(saved.processingTime,undefined)
 console.log('History route timing persistence and mixed-version resync: PASS')
}
main().catch(error=>{console.error(error);process.exitCode=1})
