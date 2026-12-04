'use client'

import { useState } from 'react'
import Image from 'next/image'
import { Button } from '@/components/ui/button'
import { getMediaUrl } from '@/lib/backend'
import { selectedStoryTake, takeReviewLabels, type StoryInput, type StoryShot } from '@/lib/story'

type Filter='all'|'pending'|'passed'|'changes_requested'|'unproduced'
const labels:Record<Filter,string>={all:'ทั้งหมด',pending:'รอตรวจ',passed:'ผ่าน',changes_requested:'ส่งแก้',unproduced:'ยังไม่ผลิต'}
export function StoryBoard({plan,selectedId,onSelect}:{plan:StoryInput;selectedId?:string;onSelect:(chapter:string,scene:string,shot:string)=>void}) {
  const [filter,setFilter]=useState<Filter>('all')
  const [page,setPage]=useState(0)
  const rows=plan.chapters.flatMap(c=>c.scenes.flatMap(sc=>sc.shots.map(shot=>({chapter:c.id,scene:sc.id,shot}))))
  const status=(s:StoryShot)=>{const t=selectedStoryTake(s);return t?t.is_current===false?'pending':t.review_status:s.job_id?'pending':'unproduced'}
  const filtered=rows.filter(r=>filter==='all'||status(r.shot)===filter)
  const pages=Math.max(1,Math.ceil(filtered.length/24))
  const visiblePage=Math.min(page,pages-1)
  return <section aria-label="สตอรีบอร์ดทั้งเรื่อง" className="flex min-w-0 flex-col gap-4 rounded-xl border border-border bg-card p-4">
    <div className="flex flex-wrap items-center justify-between gap-3"><div><h3 className="font-semibold">สตอรีบอร์ดทั้งเรื่อง</h3><p className="text-xs text-muted-foreground">เลือกช็อตเพื่อเปิดบท เทก และผลตรวจด้านล่าง</p></div><span className="text-sm text-muted-foreground">{rows.length} ช็อต</span></div>
    <div className="flex flex-wrap gap-2">{(Object.keys(labels) as Filter[]).map(key=><Button key={key} size="sm" variant={filter===key?'secondary':'outline'} aria-pressed={filter===key} onClick={()=>{setFilter(key);setPage(0)}}>{labels[key]} {key==='all'?rows.length:rows.filter(r=>status(r.shot)===key).length}</Button>)}</div>
    <div className="grid min-w-0 grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">{filtered.slice(visiblePage*24,visiblePage*24+24).map(({chapter,scene,shot})=>{const take=selectedStoryTake(shot);const review=status(shot);return <button type="button" key={shot.id} aria-pressed={shot.id===selectedId} onClick={()=>onSelect(chapter,scene,shot.id)} className={`min-w-0 overflow-hidden rounded-lg border text-left transition-colors ${shot.id===selectedId?'border-primary bg-primary/5':'border-border hover:border-primary/50'}`}>
      <div className="relative flex aspect-video items-center justify-center overflow-hidden bg-black/80 text-xs text-white/50">{take?.thumbnail_path?<Image alt="" fill unoptimized sizes="(min-width:1280px) 25vw, (min-width:640px) 50vw, 100vw" src={getMediaUrl(take.thumbnail_path)||''} className="object-cover"/>:<span>{take?.video_path?'มีคลิปพร้อมพรีวิว':'ยังไม่มีภาพตัวอย่าง'}</span>}<span className="absolute bottom-2 right-2 rounded bg-black/75 px-2 py-1 text-white">{shot.takes?.length??0} เทก · {shot.duration_seconds}s</span></div>
      <div className="flex min-w-0 flex-col gap-2 p-3"><span className="truncate text-sm font-medium">{shot.title||'ช็อตไม่มีชื่อ'}</span><span className={`text-xs ${review==='passed'?'text-emerald-500':review==='changes_requested'?'text-destructive':'text-muted-foreground'}`}>{review==='unproduced'?labels.unproduced:takeReviewLabels[review]}{take?.is_current===false?' · บทเปลี่ยนแล้ว':''}</span><p className="line-clamp-2 text-xs text-muted-foreground">{take?.review_note||shot.action||shot.prompt||'เพิ่ม Prompt เพื่อเริ่มผลิต'}</p></div>
    </button>})}</div>
    {!filtered.length?<p className="py-6 text-center text-sm text-muted-foreground">ไม่มีช็อตในสถานะนี้</p>:null}
    {pages>1?<div className="flex items-center justify-center gap-3"><Button variant="outline" size="sm" disabled={visiblePage===0} onClick={()=>setPage(visiblePage-1)}>ก่อนหน้า</Button><span className="text-xs">{visiblePage+1} / {pages}</span><Button variant="outline" size="sm" disabled={visiblePage+1>=pages} onClick={()=>setPage(visiblePage+1)}>ถัดไป</Button></div>:null}
  </section>
}
