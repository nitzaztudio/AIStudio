'use client'

import { useRef, useState } from 'react'
import { Copy, Magnet, Music2, Scissors, Trash2, Volume2, ZoomIn, ZoomOut, ArrowLeft, ArrowRight, Unplug } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { getMediaUrl } from '@/lib/backend'
import { clipDuration, formatTime } from '@/lib/editor-timeline'
import type { EditorInput, EditorLibraryShot } from '@/lib/editor'
import type { TimelineClip } from './editor-preview'
import styles from './editor-workspace.module.css'

export type EditorSelection = { kind: 'clip' | 'music'; index: number }
export function EditorTimeline({ clips, input, library, selection, time, total, durations, onSelect, onSeek, onSplit, onDuplicate, onDelete, onMove, onDetach, onReorder, onMusicStart, busy }: {
  clips: TimelineClip[]; input: EditorInput; library: EditorLibraryShot[]; selection: EditorSelection; time: number; total: number; busy: boolean
  durations: Record<string,{duration:number}>
  onSelect: (selection: EditorSelection) => void; onSeek: (time: number) => void; onSplit: () => void
  onDuplicate: () => void; onDelete: () => void; onMove: (offset: number) => void; onDetach: () => void
  onReorder: (from: number, to: number) => void; onMusicStart: (index: number, start: number) => void
}) {
  const [zoom, setZoom] = useState(65)
  const [snap, setSnap] = useState(true)
  const drag = useRef<number | null>(null)
  const musicDrag = useRef<{ index: number; x: number; start: number } | null>(null)
  const width = Math.max(650, (total + 2) * zoom)
  const ticks = Math.min(250, Math.ceil((total+2) / (zoom < 35 ? 5 : zoom < 65 ? 2 : 1)))
  const step = zoom < 35 ? 5 : zoom < 65 ? 2 : 1
  const selected = selection.kind === 'clip' ? clips[selection.index] : input.music?.[selection.index]
  function seek(clientX: number, element: HTMLElement) {
    const value = (clientX-element.getBoundingClientRect().left) / zoom
    const boundaries = clips.flatMap(clip => [clip.start, clip.start+clip.duration])
    const nearest = boundaries.find(t => Math.abs(t-value)*zoom < 8)
    onSeek(Math.max(0, Math.min(total, snap && nearest !== undefined ? nearest : value)))
  }
  return <section className={styles.timeline} aria-label="ไทม์ไลน์ตัดต่อ">
    <div className={styles.tools}>
      <span className={styles.toolLabel}>ไทม์ไลน์</span>
      <Button size="sm" variant="outline" disabled={busy || selection.kind !== 'clip' || !selected} onClick={onSplit}><Scissors />แบ่งคลิป <kbd>S</kbd></Button>
      <Button size="sm" variant="outline" disabled={busy || !selected} onClick={onDuplicate}><Copy />ทำซ้ำ</Button>
      <Button size="sm" variant="destructive" disabled={busy || !selected} onClick={onDelete}><Trash2 />ลบ</Button>
      <Button size="icon-sm" variant="ghost" aria-label="เลื่อนคลิปไปซ้าย" disabled={busy || selection.kind !== 'clip' || selection.index <= 0} onClick={() => onMove(-1)}><ArrowLeft /></Button>
      <Button size="icon-sm" variant="ghost" aria-label="เลื่อนคลิปไปขวา" disabled={busy || selection.kind !== 'clip' || selection.index >= clips.length-1} onClick={() => onMove(1)}><ArrowRight /></Button>
      <Button size="sm" variant="ghost" disabled={busy || selection.kind !== 'clip' || !selected || (input.music?.length ?? 0) >= 10} onClick={onDetach}><Unplug />แยกเสียง</Button>
      <div className={styles.zoomTools}>
        <Button size="icon-sm" variant={snap ? 'secondary' : 'ghost'} aria-label="เปิดปิด Snap" aria-pressed={snap} onClick={() => setSnap(!snap)}><Magnet /></Button>
        <Button size="icon-sm" variant="ghost" aria-label="ย่อไทม์ไลน์" onClick={() => setZoom(z => Math.max(10,z/1.4))}><ZoomOut /></Button>
        <Button size="icon-sm" variant="ghost" aria-label="ขยายไทม์ไลน์" onClick={() => setZoom(z => Math.min(240,z*1.4))}><ZoomIn /></Button>
      </div>
    </div>
    <div className={styles.timelineScroll}>
      <div className={styles.timelineCanvas} style={{ width }}>
        <div className={styles.ruler} role="slider" tabIndex={0} aria-label="ตำแหน่งเล่นบนไทม์ไลน์" aria-valuemin={0} aria-valuemax={total} aria-valuenow={Math.min(time,total)}
          onKeyDown={e => { if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); onSeek(Math.max(0,Math.min(total,time+(e.key==='ArrowRight'?.1:-.1)))) } }}
          onPointerDown={e => { e.currentTarget.setPointerCapture(e.pointerId); seek(e.clientX,e.currentTarget) }}
          onPointerMove={e => { if (e.buttons === 1) seek(e.clientX,e.currentTarget) }}>
          {Array.from({ length: ticks+1 }, (_, i) => <span key={i} style={{ left: i*step*zoom }}>{formatTime(i*step)}</span>)}
        </div>
        <div className={styles.videoLane}>
          {!clips.length ? <p className={styles.emptyTimeline}>เพิ่มคลิปเพื่อเริ่มตัดต่อ · ลากคลิปบนไทม์ไลน์เพื่อจัดลำดับ</p> : null}
          {clips.map((clip,index) => {
            const thumbnail = library.find(s => s.videoPath === clip.shot.path)?.thumbnailPath
            return <button type="button" key={`${index}-${clip.shot.path}`} disabled={busy} className={`${styles.timelineClip} ${selection.kind==='clip' && selection.index===index ? styles.clipSelected : ''}`}
              style={{ left: clip.start*zoom, width: Math.max(4,clip.duration*zoom), backgroundImage: thumbnail ? `linear-gradient(0deg,rgba(0,0,0,.8),transparent),url("${getMediaUrl(thumbnail)}")` : undefined }}
              aria-label={`เลือกคลิป ${index+1}`} aria-pressed={selection.kind==='clip' && selection.index===index}
              draggable onDragStart={() => { drag.current = index }} onDragEnd={() => { drag.current = null }}
              onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); if (drag.current !== null) onReorder(drag.current,index); drag.current=null }}
              onClick={() => { onSelect({kind:'clip',index}); onSeek(clip.start) }}>
              <span className={styles.clipName}>{index+1}. {clip.shot.label || 'คลิป'}</span><span className={styles.clipDuration}>{formatTime(clip.duration)}{clip.shot.speed && clip.shot.speed !== 1 ? ` · ${clip.shot.speed}×` : ''}</span>
              <Volume2 size={12} className={styles.clipVolume} />
            </button>
          })}
          {input.end_card ? <div className={styles.endCardBlock} style={{ left: clips.reduce((s,c)=>s+c.duration,0)*zoom, width: input.end_card.duration*zoom }}>ภาพปิดท้าย<br />{formatTime(input.end_card.duration)}</div> : null}
        </div>
        <div className={styles.musicLane}>
          <span className={styles.laneLabel}><Music2 size={12} />เสียง / เพลงประกอบ</span>
          {(input.music ?? []).map((track,index) => <button type="button" key={index} disabled={busy} className={`${styles.musicClip} ${selection.kind==='music' && selection.index===index ? styles.musicSelected : ''}`}
            aria-label={`เลือกเสียง ${index+1}`} style={{ left: track.start*zoom, top: 22+index*34, width: Math.max(4,Math.max(0,track.loop?total-track.start:Math.min(total-track.start,clipDuration(track,durations[track.path]?.duration??5)))*zoom) }}
            onClick={() => onSelect({kind:'music',index})}
            onPointerDown={e => { e.currentTarget.setPointerCapture(e.pointerId); musicDrag.current = {index,x:e.clientX,start:track.start} }}
            onPointerUp={() => { musicDrag.current = null }} onPointerCancel={() => { musicDrag.current=null }}
            onPointerMove={e => { const d=musicDrag.current; if (!d) return; const raw=Math.max(0,d.start+(e.clientX-d.x)/zoom); const target=snap ? clips.map(c=>c.start).find(t=>Math.abs(t-raw)*zoom<8) : undefined; onMusicStart(d.index,target ?? Math.round(raw*100)/100) }}><Music2 size={13} /><span>{track.label || 'แทร็กเสียง'}{track.loop ? ' · วนซ้ำ' : ''}</span></button>)}
          <div style={{ height: Math.max(60,(input.music?.length ?? 0)*34+26) }} />
        </div>
        <div className={styles.playhead} style={{ left: time*zoom }}><span /></div>
      </div>
    </div>
    <div className={styles.timelineFooter}><span>{clips.length} คลิป · {formatTime(total)} · {input.fps ?? 30} fps</span><span>ลากเพื่อเรียงคลิป · คลิกไม้บรรทัดเพื่อเลื่อนเวลา</span></div>
  </section>
}
