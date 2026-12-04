'use client'
import { useEffect, useState } from 'react'
import { toast } from 'sonner'
import { Film, Plus, Trash2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { CharacterPicker } from '@/components/characters/character-picker'
import { getMediaUrl, type QueueJobResponse } from '@/lib/backend'
import { getStoryVideoJob, storyId, selectedStoryTake, type StoryShot, type TakeReviewStatus } from '@/lib/story'
import { StoryTakes } from './story-takes'
import type { CharacterSelection } from '@/lib/characters'
import { StoryField, StoryNumber } from './story-fields'
import { GenerationTiming } from '@/components/studio/generation-timing'

export function StoryShotEditor({shot,projectId,disabled,onChange,onCharacters,onProduce,onDelete,onSelectTake,onReviewTake}:{shot?:StoryShot;projectId:string|null;disabled:boolean;onChange:(patch:Partial<StoryShot>,review?:boolean)=>void;onCharacters:(value:CharacterSelection[])=>void;onProduce:(mode?:'new'|'same')=>void;onDelete:()=>void;onSelectTake:(id:string)=>void;onReviewTake:(id:string,status:TakeReviewStatus,note:string)=>void}) {
  const [result,setResult]=useState<{id:string;job?:QueueJobResponse;error?:string}|null>(null)
  useEffect(()=>{
    const id=shot?.job_id;if(!id)return
    let alive=true,pending=false
    const poll=async()=>{if(pending)return;pending=true;try{const job=await getStoryVideoJob(id);if(alive)setResult({id,job})}catch(error){if(alive)setResult({id,error:error instanceof Error?error.message:'โหลดงานไม่สำเร็จ'})}finally{pending=false}}
    void poll();const timer=setInterval(()=>void poll(),2500)
    return()=>{alive=false;clearInterval(timer)}
  },[shot?.job_id])
  if(!shot)return <Card><CardContent className="py-12 text-center text-sm text-muted-foreground">เลือกฉาก แล้วเขียน Prompt หรือเพิ่มช็อตเองเพื่อเริ่มตรวจบท</CardContent></Card>
  const job=result?.id===shot.job_id?result.job:undefined
  const producing=job&&['PENDING','QUEUED','RUNNING','PROCESSING','UPLOADING'].includes(job.status.toUpperCase())
  return <Card><CardHeader><div className="flex items-start justify-between gap-3"><div className="flex min-w-0 flex-col gap-1"><CardTitle>ตรวจและแก้ช็อต</CardTitle><CardDescription>แก้ภาพ บทพูด และเวลาก่อนยืนยันผลิตช็อตนี้</CardDescription></div><Button size="icon-sm" variant="destructive" aria-label="ลบช็อตจากแผน" disabled={disabled} onClick={onDelete}><Trash2/></Button></div></CardHeader>
    <CardContent className="flex flex-col gap-4"><StoryTakes key={shot.id} shot={shot} disabled={disabled} onSelect={onSelectTake} onReview={onReviewTake}/><fieldset disabled={disabled} className="flex min-w-0 flex-col gap-4"><legend className="sr-only">บทและ Prompt รายช็อต</legend>
      <StoryField label="ชื่อช็อต" value={shot.title} maxLength={200} onChange={title=>onChange({title})}/>
      <StoryField label="เหตุการณ์ในช็อต" value={shot.action} rows={2} maxLength={2000} onChange={action=>onChange({action})}/>
      <StoryField label="กล้องและการเคลื่อนภาพ" value={shot.camera} maxLength={1000} onChange={camera=>onChange({camera})}/>
      <StoryNumber label="ระยะเวลาช็อต (วินาที)" value={shot.duration_seconds} min={1} max={30} onChange={duration_seconds=>onChange({duration_seconds})}/>
      <StoryField label="Prompt ภาพวิดีโอ" value={shot.prompt} rows={6} onChange={prompt=>onChange({prompt})} hint="ใส่คำอธิบายภาพ การแสดง และบรรยากาศ บทพูดให้ใส่แยกด้านล่าง"/>
      <StoryField label="Negative Prompt" value={shot.negative_prompt} rows={2} maxLength={4000} onChange={negative_prompt=>onChange({negative_prompt})}/>
      <div className="flex items-center justify-between gap-2"><h4 className="text-sm font-medium">บทพูดภาษาไทย</h4><Button size="sm" variant="outline" disabled={shot.dialogue.length>=8} onClick={()=>onChange({dialogue:[...shot.dialogue,{speaker:'',text:''}]})}><Plus/>เพิ่มบทพูด</Button></div>
      {shot.dialogue.length===0?<p className="text-xs text-muted-foreground">ช็อตนี้ไม่มีบทพูด ระบบจะใช้เสียงบรรยากาศเท่านั้น</p>:shot.dialogue.map((line,index)=><div key={index} className="flex flex-col gap-2 rounded-lg border border-border p-3"><div className="flex items-end gap-2"><div className="min-w-0 flex-1"><StoryField label={`ผู้พูด ${index+1}`} value={line.speaker} maxLength={80} onChange={speaker=>onChange({dialogue:shot.dialogue.map((d,i)=>i===index?{...d,speaker}:d)})}/></div><Button variant="ghost" size="icon-sm" aria-label={`ลบบทพูด ${index+1}`} onClick={()=>onChange({dialogue:shot.dialogue.filter((_,i)=>i!==index)})}><Trash2/></Button></div><StoryField label={`บทพูด ${index+1}`} value={line.text} rows={2} maxLength={500} onChange={text=>onChange({dialogue:shot.dialogue.map((d,i)=>i===index?{...d,text}:d)})}/></div>)}
      {shot.dialogue.reduce((sum,d)=>sum+d.text.length,0)>shot.duration_seconds*8?<p className="text-xs text-primary">บทพูดค่อนข้างยาว ควรเพิ่มเวลา หรือแบ่งบทพูดเป็นหลายช็อต</p>:null}
      <CharacterPicker projectId={projectId||''} value={shot.characters} mode="REF2VA_LOW" label="ตัวละครที่ปรากฏในช็อตนี้" onChange={onCharacters}/>
      <div className="grid gap-3 sm:grid-cols-2"><StoryField label="ความต่อเนื่องก่อนช็อต" value={shot.continuity_in} rows={2} maxLength={2000} onChange={continuity_in=>onChange({continuity_in})}/><StoryField label="สถานะเมื่อจบช็อต" value={shot.continuity_out} rows={2} maxLength={2000} onChange={continuity_out=>onChange({continuity_out})}/></div>
      <label className="flex items-start gap-3 rounded-lg border border-primary/30 bg-primary/5 p-3 text-sm"><input aria-label="ตรวจช็อตนี้แล้ว พร้อมผลิต" type="checkbox" className="mt-1 accent-primary" checked={shot.approved} disabled={!shot.prompt.trim()} onChange={e=>onChange({approved:e.target.checked,review_token:e.target.checked?storyId():null},true)}/><span>ตรวจช็อตนี้แล้ว พร้อมผลิต<span className="mt-1 block text-xs text-muted-foreground">การแก้เนื้อหาจะล้างการยืนยัน ต้องตรวจใหม่ก่อนผลิต</span></span></label>
    </fieldset><Button type="button" variant="outline" disabled={disabled||!shot.prompt.trim()} onClick={()=>{
      try {
        const dialogue = shot.dialogue.filter(line=>line.text.trim())
        localStorage.setItem('h3-story-prompt-handoff-v3',JSON.stringify({id:crypto.randomUUID(),prompt:shot.prompt,dialogue,negativePrompt:shot.negative_prompt,expiresAt:Date.now()+15*60*1000}))
        toast.success('ส่ง Prompt แล้ว — เปิดแท็บ Generator และกด Load Prompt')
      } catch { toast.error('ส่ง Prompt ไม่สำเร็จ') }
    }}>Load Prompt to Generator</Button><Button size="lg" disabled={disabled||!shot.approved||!shot.prompt.trim()||Boolean(producing)} onClick={()=>onProduce('new')}><Film/>{producing?'ช็อตนี้อยู่ในคิวผลิต':shot.job_id?'สร้างเทกใหม่ · สุ่ม Seed':'ผลิตช็อตนี้'}</Button>
    <Button variant="outline" disabled={disabled||!shot.approved||Boolean(producing)||selectedStoryTake(shot)?.seed==null} onClick={()=>onProduce('same')}>สร้างเทกใหม่ · Seed เดิมของเทกหลัก</Button>
    <p className="text-xs text-muted-foreground">บันทึกร่างก่อนส่งผลิต ใช้ REF2VA เมื่อมีภาพอ้างอิงหรือตัวละคร และใช้ T2V เมื่อไม่มีภาพ ไม่มีการผลิตช็อตอื่นอัตโนมัติ</p>
    {shot.job_id?<div className="flex min-w-0 flex-col gap-2 border-t border-border pt-3"><h4 className="text-sm font-medium">ผลจากคำสั่งผลิตล่าสุด</h4><p className="text-xs text-muted-foreground">หากแก้บทหลังผลิต วิดีโอนี้ยังเป็นผลจากคำสั่งเดิม</p>{job?<p role="status" className="text-xs">{job.status} · {Math.round(job.progress??0)}% · {job.message}</p>:null}{result?.id===shot.job_id&&result.error?<p role="alert" className="text-xs text-destructive">{result.error}</p>:null}{job?<div className="flex flex-wrap gap-3 text-xs text-muted-foreground"><GenerationTiming queue={job}/></div>:null}{job?.video_path&&!shot.takes?.length?<video controls preload="metadata" aria-label="วิดีโอช็อตที่ผลิต" src={getMediaUrl(job.video_path)||undefined} className="max-h-80 w-full rounded-lg bg-black"/>:null}</div>:null}
    </CardContent></Card>
}
