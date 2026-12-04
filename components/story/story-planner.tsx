'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { BookOpen, Check, Download, LoaderCircle, Plus, Save, Sparkles, Square, ChevronLeft, ChevronRight, Trash2 } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { ProjectPicker, CharacterPicker } from '@/components/characters/character-picker'
import type { CharacterSelection } from '@/lib/characters'
import { emptyStory, invalidateStory, isWriting, newStoryShot, resetShotReview, storyCounts, storyId,
  storyPlans, storyPlan, saveStory, writeStory, storyJobs, cancelStoryJob, produceStoryShot,
  selectStoryTake, reviewStoryTake, storyEditorInput, type TakeReviewStatus,
  type StoryInput, type StoryPlan, type StorySummary, type StoryJob, type StoryShot, type StoryScene, type StoryChapter } from '@/lib/story'
import { StoryField, StoryNumber, storySelect, storyDuration } from './story-fields'
import { StoryShotEditor } from './story-shot-editor'
import { StoryImportDialog } from './story-import-dialog'
import { StoryReferences } from './story-references'
import { uploadReferenceFiles } from '@/lib/backend'
import { emptyEditor, saveEditorDraft } from '@/lib/editor'
import { StoryBoard } from './story-board'

interface EditorState {plan:StoryInput;id?:string;revision:number;dirty:boolean}
const RECOVERY='h3-story-recovery-v1'
const jobLabels:Record<StoryJob['status'],string>={queued:'รอเขียน',running:'กำลังเขียน',completed:'เขียนเสร็จแล้ว',failed:'เขียนไม่สำเร็จ',cancelled:'หยุดแล้ว',interrupted:'ถูกขัดจังหวะ — เขียนต่อได้'}
const message=(error:unknown)=>error instanceof Error?error.message:'ดำเนินการไม่สำเร็จ'

export function StoryPlanner() {
  const [editor,setEditor]=useState<EditorState>(()=>({plan:emptyStory(),revision:0,dirty:false}))
  const current=useRef(editor)
  const [saved,setSaved]=useState<StorySummary[]>([])
  const [jobs,setJobs]=useState<StoryJob[]>([])
  const [busy,setBusy]=useState(false)
  const actionBusy=useRef(false)
  const mounted=useRef(false)
  const [error,setError]=useState('')
  const [storageError,setStorageError]=useState(false)
  const [chapterId,setChapterId]=useState('')
  const [sceneId,setSceneId]=useState('')
  const [shotId,setShotId]=useState('')
  const [shotPage,setShotPage]=useState(0)
  const [view,setView]=useState<'plan'|'board'>('plan')
  const {plan,id,revision,dirty}=editor
  const active=jobs.find(j=>j.plan_id===id&&isWriting(j))
  const locked=busy||Boolean(active)
  const chapter=plan.chapters.find(c=>c.id===chapterId)??plan.chapters[0]
  const scene=chapter?.scenes.find(s=>s.id===sceneId)??chapter?.scenes[0]
  const shot=scene?.shots.find(s=>s.id===shotId)??scene?.shots[0]
  const counts=storyCounts(plan)

  const commit=useCallback((next:EditorState)=>{
    current.current=next;setEditor(next)
    try{
      if(next.dirty)sessionStorage.setItem(RECOVERY,JSON.stringify(next))
      else sessionStorage.removeItem(RECOVERY)
      setStorageError(false)
    }catch{setStorageError(true)}
  },[])
  const adopt=useCallback((draft:StoryPlan)=>{
    commit({plan:draft,id:draft.id,revision:draft.revision,dirty:false})
    setSaved(all=>[{id:draft.id,title:draft.title,revision:draft.revision,updated_at:draft.updated_at,target_minutes:draft.target_minutes},...all.filter(d=>d.id!==draft.id)])
  },[commit])
  function update(next:StoryInput) {commit({...current.current,plan:next,dirty:true})}
  function global(changes:Partial<StoryInput>,production=false) {
    const next={...current.current.plan,...changes}
    update(production?invalidateStory(next):next)
  }
  const refresh=useCallback(async(planId:string)=>{
    try{
      const [nextJobs,next]=await Promise.all([storyJobs(planId),storyPlan(planId)])
      if(!mounted.current||current.current.id!==planId)return
      setJobs(nextJobs)
      if(!current.current.dirty&&next.revision>=current.current.revision&&JSON.stringify(next)!==JSON.stringify(current.current.plan))adopt(next)
    }catch(err){if(mounted.current&&current.current.id===planId)setError(message(err))}
  },[adopt])
  useEffect(()=>{
    mounted.current=true
    void Promise.resolve().then(()=>{
      try{
        const raw=sessionStorage.getItem(RECOVERY)
        if(raw){const found=JSON.parse(raw) as EditorState;if(found.plan&&typeof found.plan.premise==='string'&&Array.isArray(found.plan.chapters)&&found.plan.chapters.every(c=>Array.isArray(c.scenes)&&c.scenes.every(s=>Array.isArray(s.shots)))){commit({...found,dirty:true});toast.info('กู้คืนการแก้ไขที่ยังไม่บันทึกแล้ว')}}
      }catch{/* Ignore invalid recovery. */}
    })
    void storyPlans().then(data=>{if(mounted.current)setSaved(data)}).catch(err=>{if(mounted.current)setError(message(err))})
    const unload=(event:BeforeUnloadEvent)=>{if(current.current.dirty){event.preventDefault();event.returnValue=''}}
    window.addEventListener('beforeunload',unload)
    return()=>{mounted.current=false;window.removeEventListener('beforeunload',unload)}
  },[commit])
  useEffect(()=>{
    if(!id)return
    let pending=false
    const poll=async()=>{if(pending)return;pending=true;try{await refresh(id)}finally{pending=false}}
    void poll();const timer=setInterval(()=>void poll(),2200)
    return()=>clearInterval(timer)
  },[id,refresh])
  useEffect(()=>{
    // Discover external MCP imports without adopting them over an unsaved draft.
    let live=true,pending=false
    const poll=async()=>{if(pending)return;pending=true;try{const data=await storyPlans();if(live)setSaved(data)}catch{/* Existing drafts remain usable while offline. */}finally{pending=false}}
    const timer=setInterval(()=>void poll(),5000)
    const focus=()=>void poll()
    window.addEventListener('focus',focus)
    return()=>{live=false;clearInterval(timer);window.removeEventListener('focus',focus)}
  },[])
  async function perform(fn:()=>Promise<void>) {
    if(actionBusy.current)return
    actionBusy.current=true;setBusy(true);setError('')
    try{await fn()}catch(err){setError(message(err));toast.error(message(err))}finally{actionBusy.current=false;setBusy(false)}
  }
  async function save() {
    const value=current.current
    if(value.id&&!value.dirty)return {...value.plan,id:value.id,revision:value.revision} as StoryPlan
    const next=await saveStory(value.plan,value.id,value.revision)
    adopt(next);return next
  }
  function discardAllowed(){return !current.current.dirty||window.confirm('มีการแก้ไขที่ยังไม่บันทึก ต้องการละทิ้งเพื่อเปลี่ยนร่างเรื่องหรือไม่?')}
  function newPlan(){if(!discardAllowed())return;commit({plan:emptyStory(),revision:0,dirty:false});setJobs([]);setError('');setChapterId('');setSceneId('');setShotId('')}
  function selectPlan(nextId:string){if(!nextId){newPlan();return}if(discardAllowed())void perform(async()=>{adopt(await storyPlan(nextId));setJobs([]);setChapterId('');setSceneId('');setShotId('')})}
  async function write(kind:StoryJob['kind']) {
    let replace=false
    if((kind==='outline'&&plan.chapters.length)||(kind==='chapter'&&chapter?.scenes.length)){
      if(!window.confirm('เขียนส่วนนี้ใหม่และแทนที่ฉาก/ช็อตเดิมหรือไม่? ไฟล์วิดีโอที่ผลิตไว้ยังอยู่ในประวัติ'))return
      replace=true
    }
    await perform(async()=>{
      if(!current.current.plan.premise.trim())throw new Error('กรุณาระบุแนวคิดหรือโจทย์เรื่องก่อน')
      const draft=await save()
      const job=await writeStory(draft.id,{kind,revision:draft.revision,replace,chapter_id:chapter?.id,scene_id:scene?.id})
      setJobs(all=>[job,...all.filter(j=>j.id!==job.id)]);toast.success('เพิ่มงานเขียนเรื่องในคิวแล้ว — ยังไม่มีการผลิตวิดีโอ')
    })
  }
  function updateChapter(patch:Partial<StoryChapter>) {
    if(!chapter)return
    global({chapters:plan.chapters.map(c=>c.id===chapter.id?{...c,...patch}:c)})
  }
  function setReferenceNames(scope:'chapter'|'scene', names:string[], chapterKey=chapter?.id, sceneKey=scene?.id) {
    const draft=current.current.plan
    const chapters=draft.chapters.map(c=>{
      if(c.id!==chapterKey)return c
      const next={...c,...(scope==='chapter'?{reference_names:names}:{})}
      next.scenes=c.scenes.map(sc=>{
        const updated=scope==='scene'&&sc.id===sceneKey?{...sc,reference_names:names}:sc
        const previous=sc.reference_names?.length?sc.reference_names:c.reference_names??[]
        const effective=updated.reference_names?.length?updated.reference_names:next.reference_names??[]
        return JSON.stringify(previous)===JSON.stringify(effective)?updated:{...updated,shots:updated.shots.map(resetShotReview)}
      })
      return next
    })
    update({...draft,chapters})
  }
  async function uploadReferences(scope:'chapter'|'scene', files:File[]) {
    if(locked||!chapter||scope==='scene'&&!scene)return
    const chapterKey=chapter.id,sceneKey=scene?.id
    const names=(scope==='chapter'?chapter.reference_names:scene?.reference_names)??[]
    await perform(async()=>{
      if(names.length+files.length>9)throw new Error('ภาพอ้างอิงต่อตอนหรือฉากต้องไม่เกิน 9 รูป')
      if(files.some(file=>! /\.(png|jpe?g|webp|bmp)$/i.test(file.name)))throw new Error('กรุณาเลือกภาพ PNG, JPEG, WebP หรือ BMP')
      const uploaded=await uploadReferenceFiles(files)
      if(uploaded.length!==files.length||uploaded.some(item=>item.type!=='IMAGE'))throw new Error('อัปโหลดภาพไม่ครบ กรุณาลองใหม่')
      setReferenceNames(scope,[...names,...uploaded.map(item=>item.stored_filename)],chapterKey,sceneKey)
      toast.success('เพิ่มภาพอ้างอิงแล้ว กรุณาบันทึกร่างและตรวจยืนยันช็อตก่อนผลิต')
    })
  }
  function removeChapter() {
    if(locked||!chapter)return
    const shotCount=chapter.scenes.reduce((sum,s)=>sum+s.shots.length,0)
    if(!window.confirm(`ลบตอน “${chapter.title}” พร้อม ${chapter.scenes.length} ฉากและ ${shotCount} ช็อตหรือไม่? ไฟล์วิดีโอเดิมยังอยู่ในประวัติ หลังลบให้กดบันทึกร่างเรื่อง`))return
    const index=plan.chapters.findIndex(c=>c.id===chapter.id)
    const chapters=plan.chapters.filter(c=>c.id!==chapter.id)
    global({chapters})
    setChapterId(chapters[Math.min(index,chapters.length-1)]?.id??'')
    setSceneId('');setShotId('');setShotPage(0)
  }
  function removeScene() {
    if(locked||!chapter||!scene)return
    if(!window.confirm(`ลบฉาก “${scene.title}” พร้อม ${scene.shots.length} ช็อตหรือไม่? ไฟล์วิดีโอเดิมยังอยู่ในประวัติ หลังลบให้กดบันทึกร่างเรื่อง`))return
    const index=chapter.scenes.findIndex(s=>s.id===scene.id)
    const scenes=chapter.scenes.filter(s=>s.id!==scene.id)
    updateChapter({scenes})
    setSceneId(scenes[Math.min(index,scenes.length-1)]?.id??'')
    setShotId('');setShotPage(0)
  }
  function updateScene(patch:Partial<StoryScene>,invalidate=true) {
    if(!chapter||!scene)return
    const next={...scene,...patch}
    if(invalidate)next.shots=next.shots.map(resetShotReview)
    global({chapters:plan.chapters.map(c=>c.id===chapter.id?{...c,scenes:c.scenes.map(s=>s.id===scene.id?next:s)}:c)})
  }
  function updateShot(patch:Partial<StoryShot>,review=false) {
    if(!scene||!shot)return
    updateScene({shots:scene.shots.map(s=>s.id===shot.id?(review?{...s,...patch}:resetShotReview({...s,...patch})):s)},false)
  }
  function shotCharacters(characters:CharacterSelection[]) {
    if(!scene||!shot||!chapter)return
    const merged=[...plan.characters]
    for(const value of characters)if(!merged.some(c=>c.id===value.id))merged.push(value)
    if(merged.length>9){toast.error('เลือกตัวละครต่อเรื่องได้สูงสุด 9 ตัว');return}
    const next=invalidateStory({...plan,characters:merged})
    next.chapters=next.chapters.map(c=>c.id===chapter.id?{...c,scenes:c.scenes.map(sc=>sc.id===scene.id?{...sc,shots:sc.shots.map(s=>s.id===shot.id?{...s,characters}:s)}:sc)}:c)
    update(next)
  }
  function addShot(){if(!scene)return;const next=newStoryShot(plan.shot_seconds);updateScene({shots:[...scene.shots,next]},false);setShotId(next.id);setShotPage(Math.floor(scene.shots.length/30))}
  function removeShot(){if(!scene||!shot)return;if(!window.confirm('นำช็อตนี้ออกจากแผนหรือไม่? ไฟล์วิดีโอเดิมจะยังอยู่ในประวัติ'))return;updateScene({shots:scene.shots.filter(s=>s.id!==shot.id)},false);setShotId('')}
  async function produce(mode:'new'|'same'='new'){if(!shot)return;await perform(async()=>{
    const draft=await save()
    const savedShot=draft.chapters.flatMap(c=>c.scenes).flatMap(sc=>sc.shots).find(s=>s.id===shot.id)
    if(!savedShot?.approved)throw new Error('เนื้อหาช็อตมีการเปลี่ยนแปลง กรุณาตรวจและยืนยันช็อตนี้อีกครั้ง')
    const result=await produceStoryShot(draft.id,shot.id,draft.revision,mode)
    adopt(result.plan);toast.success('ส่งผลิตเฉพาะช็อตที่เลือกแล้ว')
  })}
  async function selectTake(jobId:string){if(!shot)return;await perform(async()=>{
    const draft=await save();adopt(await selectStoryTake(draft.id,shot.id,draft.revision,jobId));toast.success('เลือกเทกหลักแล้ว')
  })}
  async function reviewTake(jobId:string,status:TakeReviewStatus,note:string){if(!shot)return;await perform(async()=>{
    const draft=await save();adopt(await reviewStoryTake(draft.id,shot.id,draft.revision,jobId,status,note));toast.success('บันทึกผลตรวจคลิปแล้ว')
  })}
  async function sendToEditor(){await perform(async()=>{
    const draft=await save()
    const selected=await storyEditorInput(draft.id,draft.revision)
    const next=await saveEditorDraft({...emptyEditor(),...selected})
    toast.success(`สร้างร่าง Editor “${next.title}” แล้ว ${selected.shots.length} ช็อต — เปิดเมนู Auto Video Editor แล้วเลือกชื่อร่างนี้`)
  })}
  function backup(){const blob=new Blob([JSON.stringify({...plan,id,revision},null,2)],{type:'application/json'});const url=URL.createObjectURL(blob);const anchor=document.createElement('a');anchor.href=url;anchor.download=`story-${id||'draft'}.json`;anchor.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}

  const shotEditor=<StoryShotEditor onSelectTake={jobId=>void selectTake(jobId)} onReviewTake={(jobId,status,note)=>void reviewTake(jobId,status,note)} shot={shot} projectId={plan.project_id} disabled={locked} onChange={updateShot} onCharacters={shotCharacters} onProduce={mode=>void produce(mode)} onDelete={removeShot}/>
  const storyboard=<StoryBoard plan={plan} selectedId={shot?.id} onSelect={(c,sc,s)=>{setChapterId(c);setSceneId(sc);setShotId(s);const target=plan.chapters.find(x=>x.id===c)?.scenes.find(x=>x.id===sc);setShotPage(Math.floor(Math.max(0,target?.shots.findIndex(x=>x.id===s)??0)/30));document.getElementById('story-shot-workspace')?.scrollIntoView({behavior:'smooth',block:'start'})}}/>

  return <div className="mx-auto flex max-w-[1600px] min-w-0 flex-col gap-5">
    <div className="flex flex-wrap items-center gap-3"><StoryImportDialog disabled={locked} projectId={plan.project_id} canImport={discardAllowed} onImported={draft=>{adopt(draft);setJobs([]);setChapterId('');setSceneId('');setShotId('');setShotPage(0)}}/><span className="text-xs text-muted-foreground">เรื่องที่ส่งผ่าน MCP จะปรากฏในรายการร่างอัตโนมัติ</span></div>
    <header className="flex flex-wrap items-start justify-between gap-3"><div className="flex flex-col gap-2"><h2 className="flex items-center gap-2 text-2xl font-semibold"><BookOpen className="size-6 text-primary"/>วางเรื่องทั้งเรื่อง</h2><p className="max-w-3xl text-sm leading-relaxed text-muted-foreground">จากไอเดียสู่บทและ Prompt ทั้งเรื่อง · แก้ไขก่อนผลิตรายช็อต · รองรับเรื่องสั้นและเรื่องยาวสูงสุด 720 นาที</p></div><Badge variant="secondary">เขียนเรื่อง → ตรวจช็อต → ผลิตทีละช็อต</Badge></header>
    <div className="flex flex-wrap items-center gap-2"><select aria-label="เปิดร่างเรื่อง" value={id||''} disabled={busy} className={`${storySelect} sm:max-w-xs`} onChange={e=>selectPlan(e.target.value)}><option value="">ร่างเรื่องใหม่</option>{saved.map(s=><option key={s.id} value={s.id}>{s.title||'เรื่องไม่มีชื่อ'} · {s.target_minutes} นาที</option>)}</select><Button variant="outline" disabled={busy} onClick={newPlan}><Plus/>เรื่องใหม่</Button><Button disabled={locked} onClick={()=>void perform(async()=>{await save();toast.success('บันทึกร่างเรื่องแล้ว')})}>{busy?<LoaderCircle className="animate-spin"/>:<Save/>}บันทึกร่างเรื่อง</Button><Button variant="ghost" onClick={backup}><Download/>สำรอง JSON</Button><span className="text-xs text-muted-foreground">{dirty?'มีการแก้ไขที่ยังไม่บันทึก':id?'บันทึกแล้ว':'ยังไม่มีร่างบน Backend'}</span></div>
    {error?<div role="alert" className="rounded-lg border border-destructive/40 bg-destructive/5 p-3 text-sm text-destructive">{error}</div>:null}
    {storageError?<p role="alert" className="text-sm text-destructive">พื้นที่กู้คืนในเบราว์เซอร์ไม่พอ กรุณาบันทึกบน Backend หรือดาวน์โหลด JSON</p>:null}
    {active?<div role="status" className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-primary/30 bg-primary/5 p-3"><div className="min-w-0"><p className="flex items-center gap-2 text-sm font-medium"><LoaderCircle className="size-4 animate-spin"/>{jobLabels[active.status]}</p><p className="mt-1 break-words text-xs text-muted-foreground">{active.stage} · บันทึกความคืบหน้าหลังแต่ละชุด · งานข้อความใช้คิว ComfyUI ร่วมกับวิดีโอ</p>{active.cancel_requested?<p className="mt-1 text-xs">กำลังรอหยุดหลังชุดปัจจุบัน</p>:null}</div><Button variant="outline" disabled={busy||active.cancel_requested} onClick={()=>void perform(async()=>{const next=await cancelStoryJob(active.id);setJobs(all=>all.map(j=>j.id===next.id?next:j))})}><Square/>หยุดหลังชุดปัจจุบัน</Button></div>:null}
    {!active&&jobs[0]?.status==='completed'?<p role="status" className="rounded-lg border border-border p-3 text-sm">เขียนส่วนที่ขอเสร็จแล้ว เลือกช็อตเพื่อตรวจและแก้ก่อนผลิต</p>:null}
    {!active&&['interrupted','cancelled'].includes(jobs[0]?.status??'')?<p role="status" className="text-sm text-muted-foreground">งานเขียนหยุดแล้ว ความคืบหน้ายังอยู่ กดเขียนต่อส่วนที่เหลือได้</p>:null}
    {!active&&jobs[0]?.error?<p role="alert" className="rounded-lg border border-destructive/30 p-3 text-sm text-destructive">{jobs[0].error} · ช่วงที่เขียนสำเร็จยังอยู่ กดเขียนต่อเพื่อทำส่วนที่เหลือ</p>:null}
    <div className="flex flex-wrap gap-2" aria-label="มุมมอง Story"><Button variant={view==='plan'?'secondary':'outline'} aria-pressed={view==='plan'} onClick={()=>setView('plan')}>วางเรื่องและแก้บท</Button><Button variant={view==='board'?'secondary':'outline'} aria-pressed={view==='board'} onClick={()=>setView('board')}>สตอรีบอร์ด / ตรวจเทก</Button></div>
    {view==='plan'?<>
    <Card><CardHeader><CardTitle>1. โจทย์และความจำกลางของเรื่อง</CardTitle><CardDescription>ระบุพล็อต ตัวละคร และกฎความต่อเนื่องให้ AI ใช้ร่วมกันทุกตอน</CardDescription></CardHeader><CardContent><fieldset disabled={locked} className="flex min-w-0 flex-col gap-4"><legend className="sr-only">ตั้งค่าเรื่อง</legend>
      <div className="grid gap-4 md:grid-cols-2"><StoryField label="ชื่อเรื่อง" value={plan.title} maxLength={200} onChange={title=>global({title})}/><StoryField label="แนวเรื่อง" value={plan.genre} maxLength={200} onChange={genre=>global({genre})}/></div>
      <StoryField label="แนวคิดหรือโจทย์เรื่อง" value={plan.premise} rows={4} onChange={premise=>global({premise})} hint="บอกตัวเอก เป้าหมาย ความขัดแย้ง กลุ่มผู้ชม และตอนจบที่ต้องการ"/>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4"><StoryNumber label="ความยาวเป้าหมาย (นาที)" min={1/60} max={720} value={plan.target_minutes} onChange={target_minutes=>global({target_minutes})}/><StoryNumber label="เวลาต่อช็อตเริ่มต้น (วินาที)" min={3} max={15} value={plan.shot_seconds} onChange={shot_seconds=>global({shot_seconds:Math.round(shot_seconds)})}/><label className="flex flex-col gap-1.5 text-sm">ขนาดผลิต<select className={storySelect} aria-label="ขนาดผลิตเรื่อง" value={plan.resolution} onChange={e=>global({resolution:e.target.value},true)}>{['0.5 MP','1 MP','2 MP'].map(r=><option key={r}>{r}</option>)}</select></label><label className="flex flex-col gap-1.5 text-sm">อัตราส่วนภาพ<select className={storySelect} aria-label="อัตราส่วนภาพเรื่อง" value={plan.aspect_ratio} onChange={e=>global({aspect_ratio:e.target.value},true)}>{['16:9 (Widescreen)','9:16 (Portrait)','1:1 (Square)'].map(r=><option key={r}>{r}</option>)}</select></label></div>
      <StoryField label="สไตล์ภาพและการเล่าเรื่อง" value={plan.style} rows={2} maxLength={4000} onChange={style=>global({style},true)}/>
      <ProjectPicker value={plan.project_id||''} onChange={value=>{const next=invalidateStory({...plan,project_id:value||null,characters:[]});next.chapters=next.chapters.map(c=>({...c,scenes:c.scenes.map(sc=>({...sc,shots:sc.shots.map(s=>({...s,characters:[]}))}))}));update(next)}}/>
      <CharacterPicker projectId={plan.project_id||''} value={plan.characters} mode="REF2VA_LOW" label="ตัวละครในเรื่อง" onChange={characters=>{const allowed=new Set(characters.map(c=>c.id));const next=invalidateStory({...plan,characters});next.chapters=next.chapters.map(c=>({...c,scenes:c.scenes.map(sc=>({...sc,shots:sc.shots.map(s=>({...s,characters:s.characters.filter(c=>allowed.has(c.id))}))}))}));update(next)}}/>
      <div className="grid gap-4 xl:grid-cols-2"><StoryField label="เรื่องย่อทั้งเรื่อง" value={plan.synopsis} rows={5} onChange={synopsis=>global({synopsis})}/><StoryField label="ความจำกลาง / กฎของเรื่อง" value={plan.bible} rows={5} maxLength={16000} onChange={bible=>global({bible},true)} hint="ตัวละคร ความสัมพันธ์ ปมสำคัญ สถานที่ ชุด เวลา และข้อห้ามที่ต้องคงไว้"/></div>
    </fieldset><div className="mt-4 flex flex-wrap gap-2"><Button variant="secondary" disabled={locked||!plan.premise.trim()} onClick={()=>void write('outline')}><Sparkles/>คิดโครงเรื่อง</Button><Button disabled={locked||!plan.premise.trim()} onClick={()=>void write('all')}><Sparkles/>{counts.shots?'เขียนต่อส่วนที่เหลือทั้งเรื่อง':'เขียนบทและ Prompt ทั้งเรื่อง'}</Button></div><p className="mt-2 text-xs leading-relaxed text-muted-foreground">AI เขียนเป็นตอนและชุดละไม่เกิน 12 ช็อต หยุดแล้วกลับมาเขียนต่อได้ ขั้นตอนนี้ยังไม่ผลิตวิดีโอ เปลี่ยนความยาวแล้วให้คิดโครงเรื่องใหม่เพื่อแบ่งเวลาใหม่</p></CardContent></Card>
    <div className="flex flex-wrap gap-2"><Badge variant="outline">{counts.chapters} ตอน</Badge><Badge variant="outline">{counts.scenes} ฉาก</Badge><Badge variant="outline">{counts.shots} ช็อต / คาดการณ์ {counts.expectedShots||Math.ceil(plan.target_minutes*60/plan.shot_seconds)}</Badge><Badge variant="outline">Prompt ที่มีแล้ว {storyDuration(counts.seconds)}</Badge><Badge variant="outline">ส่งผลิตแล้ว {counts.produced} ช็อต</Badge></div>
    <div className="grid min-w-0 items-start gap-5 xl:grid-cols-[280px_minmax(0,1fr)]"><aside className="flex min-w-0 flex-col gap-3"><div className="flex items-center justify-between"><h3 className="font-medium">2. ตอนและฉาก</h3><Button size="icon-sm" variant="outline" aria-label="เพิ่มตอนเอง" disabled={locked||plan.chapters.length>=72} onClick={()=>{const next:StoryChapter={id:storyId(),title:`ตอน ${plan.chapters.length+1}`,summary:'',duration_seconds:Math.min(600,Math.max(1,Math.round(plan.target_minutes*60))),scenes:[]};global({chapters:[...plan.chapters,next]});setChapterId(next.id)}}><Plus/></Button></div>
      {!plan.chapters.length?<p className="rounded-lg border border-dashed border-border p-5 text-sm leading-relaxed text-muted-foreground">กรอกโจทย์ แล้วกดคิดโครงเรื่อง หรือเพิ่มตอนด้วยปุ่ม +</p>:null}
      <div className="flex max-h-[42rem] flex-col gap-2 overflow-y-auto pr-1">{plan.chapters.map((c,index)=><div key={c.id} className="min-w-0 rounded-lg border border-border"><button type="button" className={`flex w-full min-w-0 flex-col gap-1 rounded-lg p-3 text-left ${chapter?.id===c.id?'bg-primary/10 text-primary':'hover:bg-muted'}`} onClick={()=>{setChapterId(c.id);setSceneId('');setShotId('');setShotPage(0)}}><span className="truncate text-sm font-medium">{index+1}. {c.title}</span><span className="text-xs text-muted-foreground">{storyDuration(c.duration_seconds)} · {c.scenes.length} ฉาก</span></button>{chapter?.id===c.id?<div className="flex flex-col gap-1 border-t border-border p-2">{c.scenes.map((sc,i)=><button type="button" key={sc.id} className={`rounded-md px-2 py-2 text-left text-xs ${scene?.id===sc.id?'bg-secondary text-secondary-foreground':'text-muted-foreground hover:bg-muted'}`} onClick={()=>{setSceneId(sc.id);setShotId('');setShotPage(0)}}><span className="line-clamp-2">ฉาก {i+1} · {sc.title}</span><span className="mt-1 block text-[10px]">{sc.shots.length} ช็อต · {storyDuration(sc.duration_seconds)}</span></button>)}</div>:null}</div>)}</div>
    </aside><div className="flex min-w-0 flex-col gap-4">{chapter?<Card><CardHeader><CardTitle>แก้โครงตอนและฉาก</CardTitle><Button variant="destructive" size="sm" disabled={locked} onClick={removeChapter}><Trash2/>ลบตอนนี้</Button></CardHeader><CardContent className="flex min-w-0 flex-col gap-4"><StoryReferences scope="ตอน" names={chapter.reference_names??[]} disabled={locked} onUpload={files=>void uploadReferences('chapter',files)} onRemove={index=>setReferenceNames('chapter',(chapter.reference_names??[]).filter((_,i)=>i!==index))}/><fieldset disabled={locked} className="grid min-w-0 gap-3"><legend className="sr-only">ข้อมูลตอนและฉาก</legend><StoryField label="ชื่อตอน" value={chapter.title} maxLength={200} onChange={title=>updateChapter({title})}/><StoryField label="เนื้อหาตอน" value={chapter.summary} rows={3} maxLength={4000} onChange={summary=>updateChapter({summary})}/><StoryNumber label="เวลาเป้าหมายของตอน (วินาที)" value={chapter.duration_seconds} onChange={duration_seconds=>updateChapter({duration_seconds:Math.round(duration_seconds)})}/></fieldset><div className="flex flex-wrap gap-2"><Button variant="secondary" disabled={locked} onClick={()=>void write('chapter')}><Sparkles/>แตกฉากของตอนนี้</Button><Button variant="outline" disabled={locked||chapter.scenes.length>=120} onClick={()=>{const next:StoryScene={id:storyId(),title:`ฉาก ${chapter.scenes.length+1}`,summary:'',location:'',time_of_day:'',continuity_in:'',continuity_out:'',duration_seconds:Math.min(120,chapter.duration_seconds),shots:[]};updateChapter({scenes:[...chapter.scenes,next]});setSceneId(next.id)}}><Plus/>เพิ่มฉากเอง</Button></div>
      {scene?<><div className="border-t border-border"/><div className="flex justify-end"><Button variant="destructive" size="sm" disabled={locked} onClick={removeScene}><Trash2/>ลบฉากนี้</Button></div><StoryReferences scope="ฉาก" names={scene.reference_names??[]} inherited={chapter.reference_names?.length??0} disabled={locked} onUpload={files=>void uploadReferences('scene',files)} onRemove={index=>setReferenceNames('scene',(scene.reference_names??[]).filter((_,i)=>i!==index))}/><fieldset disabled={locked} className="grid min-w-0 gap-3"><legend className="sr-only">ฉากที่เลือก</legend><StoryField label="ชื่อฉาก" value={scene.title} maxLength={200} onChange={title=>updateScene({title})}/><StoryField label="เหตุการณ์และเป้าหมายฉาก" value={scene.summary} rows={3} maxLength={4000} onChange={summary=>updateScene({summary})}/><div className="grid gap-3 md:grid-cols-2"><StoryField label="สถานที่ฉาก" value={scene.location} maxLength={1000} onChange={location=>updateScene({location})}/><StoryField label="เวลาและแสงของฉาก" value={scene.time_of_day} maxLength={300} onChange={time_of_day=>updateScene({time_of_day})}/></div><StoryNumber label="เวลาเป้าหมายฉาก (วินาที)" max={1800} value={scene.duration_seconds} onChange={duration_seconds=>updateScene({duration_seconds:Math.round(duration_seconds)})}/><div className="grid gap-3 md:grid-cols-2"><StoryField label="สถานะเริ่มฉาก" value={scene.continuity_in} rows={2} maxLength={2000} onChange={continuity_in=>updateScene({continuity_in})}/><StoryField label="สถานะจบฉาก" value={scene.continuity_out} rows={2} maxLength={2000} onChange={continuity_out=>updateScene({continuity_out})}/></div></fieldset><Button variant="secondary" disabled={locked||scene.shots.length>=Math.ceil(scene.duration_seconds/plan.shot_seconds)} onClick={()=>void write('shots')}><Sparkles/>เขียน Prompt ชุดถัดไปของฉากนี้ (ไม่เกิน 12 ช็อต)</Button></>:null}
    </CardContent></Card>:null}
    {scene?<div id="story-shot-workspace" className="grid min-w-0 items-start gap-4 lg:grid-cols-[190px_minmax(0,1fr)]"><div className="flex min-w-0 flex-col gap-2"><div className="flex items-center justify-between"><h3 className="text-sm font-medium">3. เลือกช็อต ({scene.shots.length})</h3><Button size="icon-sm" variant="outline" aria-label="เพิ่มช็อตเอง" disabled={locked||scene.shots.length>=600} onClick={addShot}><Plus/></Button></div><div className="flex max-h-[35rem] flex-col gap-1 overflow-y-auto">{scene.shots.slice(shotPage*30,shotPage*30+30).map((s,index)=><button type="button" key={s.id} onClick={()=>setShotId(s.id)} className={`flex min-w-0 flex-col gap-1 rounded-lg border p-2 text-left ${shot?.id===s.id?'border-primary/60 bg-primary/5':'border-border hover:bg-muted'}`}><span className="line-clamp-2 text-xs font-medium">{shotPage*30+index+1}. {s.title||'ยังไม่มีชื่อ'}</span><span className="text-[10px] text-muted-foreground">{s.duration_seconds}s · {s.approved?'บทตรวจแล้ว':'บทรอตรวจ'}{s.job_id?' · มีงานผลิต':''}</span></button>)}</div>{scene.shots.length>30?<div className="flex items-center justify-between gap-2"><Button size="icon-sm" aria-label="ช็อตหน้าก่อน" variant="ghost" disabled={shotPage===0} onClick={()=>setShotPage(p=>Math.max(0,p-1))}><ChevronLeft/></Button><span className="text-xs">{shotPage+1}</span><Button size="icon-sm" aria-label="ช็อตหน้าถัดไป" variant="ghost" disabled={(shotPage+1)*30>=scene.shots.length} onClick={()=>setShotPage(p=>p+1)}><ChevronRight/></Button></div>:null}</div>{shotEditor}</div>:null}
    </div></div>
    </>:<div className="grid min-w-0 items-start gap-4 xl:grid-cols-[minmax(0,1.4fr)_minmax(360px,1fr)]">{storyboard}<div id="story-shot-workspace" className="min-w-0">{shotEditor}</div></div>}
    <div className="flex flex-wrap items-center gap-3 rounded-xl border border-border p-4"><Button disabled={locked||!counts.produced} onClick={()=>void sendToEditor()}>ส่งเทกหลักที่ผ่านตรวจไป Editor</Button><p className="text-xs text-muted-foreground">สร้างร่างใหม่ตามลำดับช็อต ข้ามเทกที่ยังไม่ผ่านหรือมาจากบทเก่า ร่าง Editor เดิมยังอยู่</p></div>
    <p className="flex items-start gap-2 text-xs leading-relaxed text-muted-foreground"><Check className="mt-0.5 size-4 shrink-0"/>บทและ Prompt เป็นร่างที่ต้องตรวจสอบ ความยาวจริงขึ้นกับช็อตที่ผลิตและการตัดต่อ การเขียนทั้งเรื่องจะไม่สั่งผลิตวิดีโอให้เอง</p>
  </div>
}
