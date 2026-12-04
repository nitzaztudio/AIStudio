'use client'

import { useState } from 'react'
import { Check, Flag, Star } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { getMediaUrl } from '@/lib/backend'
import { selectedStoryTake, takeReviewLabels, type StoryShot, type StoryTake, type TakeReviewStatus } from '@/lib/story'
import { StoryField } from './story-fields'

function TakeReview({take,disabled,onReview}:{take:StoryTake;disabled:boolean;onReview:(status:TakeReviewStatus,note:string)=>void}) {
  const [note,setNote]=useState(take.review_note)
  const done=take.status==='DONE'&&Boolean(take.video_path)
  return <div className="flex flex-col gap-3">
    <StoryField label="โน้ตตรวจคลิป / เหตุผลที่ส่งแก้" value={note} maxLength={4000} rows={3} onChange={setNote}/>
    <div className="flex flex-wrap gap-2">
      <Button disabled={disabled||!done||take.is_current===false} onClick={()=>onReview('passed',note)}><Check/>ผ่าน</Button>
      <Button variant="destructive" disabled={disabled||!done} onClick={()=>onReview('changes_requested',note)}><Flag/>ส่งแก้</Button>
      <Button variant="outline" disabled={disabled||!done} onClick={()=>onReview('pending',note)}>รอตรวจ</Button>
      <Button variant="ghost" disabled={disabled||!done} onClick={()=>onReview(take.review_status,note)}>บันทึกโน้ต</Button>
    </div>
  </div>
}

export function StoryTakes({shot,disabled,onSelect,onReview}:{shot:StoryShot;disabled:boolean;onSelect:(id:string)=>void;onReview:(id:string,status:TakeReviewStatus,note:string)=>void}) {
  const [viewId,setViewId]=useState<string|null>(null)
  const takes=shot.takes??[]
  const selected=selectedStoryTake(shot)
  const viewed=takes.find(t=>t.job_id===viewId)??selected??takes.at(-1)
  if(!viewed)return <p className="rounded-lg border border-dashed p-5 text-sm text-muted-foreground">ยังไม่มีเทก ผลิตช็อตนี้เพื่อเริ่มเก็บประวัติวิดีโอ</p>
  return <section aria-label="เทกและการตรวจคลิป" className="flex min-w-0 flex-col gap-4 rounded-xl border border-border p-4">
    <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="font-semibold">เทกและการตรวจคลิป <span className="text-muted-foreground">({takes.length})</span></h3><span className="text-xs text-muted-foreground">การตรวจคลิปแยกจากการยืนยันบทก่อนผลิต</span></div>
    <div className="flex flex-wrap gap-2" role="group" aria-label="เลือกดูเทก">{takes.map((t,i)=><Button key={t.job_id} size="sm" variant={viewed.job_id===t.job_id?'secondary':'outline'} aria-pressed={viewed.job_id===t.job_id} onClick={()=>setViewId(t.job_id)}>{t.job_id===shot.selected_take_id?<Star className="text-primary"/>:null}Take {i+1} · {t.status==='DONE'?takeReviewLabels[t.review_status]:t.status}</Button>)}</div>
    <div className="flex flex-wrap items-center gap-2 text-xs"><span className="rounded bg-muted px-2 py-1">{takeReviewLabels[viewed.review_status]}</span><span>Seed {viewed.seed??'ยังไม่ทราบ'}</span>{viewed.is_current===false?<span className="text-destructive">สร้างจากบทเดิม — ต้องผลิตตามบทล่าสุดก่อนส่ง Editor</span>:null}</div>
    {viewed.video_path?<video key={viewed.job_id} controls preload="metadata" aria-label={`พรีวิว Take ${takes.indexOf(viewed)+1}`} src={getMediaUrl(viewed.video_path)||undefined} className="max-h-96 w-full rounded-lg bg-black"/>:<p role="status" className="rounded-lg bg-muted p-5 text-sm">{viewed.status} · {viewed.message||'ยังไม่มีคลิปให้ตรวจ'}</p>}
    <Button variant="outline" disabled={disabled||viewed.status!=='DONE'||!viewed.video_path||viewed.job_id===shot.selected_take_id} onClick={()=>onSelect(viewed.job_id)}><Star/>{viewed.job_id===shot.selected_take_id?'เทกหลักที่เลือก':'เลือกเป็นเทกหลัก'}</Button>
    <fieldset disabled={disabled} className="min-w-0"><legend className="sr-only">ผลตรวจเทกที่เลือกดู</legend><TakeReview key={`${viewed.job_id}:${viewed.review_note}`} take={viewed} disabled={disabled} onReview={(status,note)=>onReview(viewed.job_id,status,note)}/></fieldset>
    <p className="text-xs text-muted-foreground">ส่ง Editor เฉพาะเทกหลักที่ผ่านตรวจและตรงกับบทที่บันทึกไว้ การสร้างใหม่จะเก็บเทกหลักเดิมไว้</p>
  </section>
}
