'use client'

import { useEffect, useRef, useState } from 'react'
import { Copy, Magnet, Music2, Scissors, Trash2, Volume2, VolumeX, ZoomIn, ZoomOut, ArrowLeft, ArrowRight, Unplug, Type, Layers, Scan } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { getMediaUrl } from '@/lib/backend'
import { clipDuration, formatTime } from '@/lib/editor-timeline'
import type { EditorInput, EditorLibraryShot } from '@/lib/editor'
import type { TimelineClip } from './editor-preview'
import styles from './editor-workspace.module.css'
import { layerEnd } from '@/lib/editor-layers'
import { trimClipEdge } from '@/lib/editor-operations'
import type { EditorShot } from '@/lib/editor'
import { fitTimelineZoom, stepFrame } from '@/lib/editor-finishing'
import { EditorWaveformView } from './editor-waveform'

export type EditorSelection = { kind: 'clip' | 'music' | 'layer'; index: number }
export function EditorTimeline({ clips, input, library, selection, time, total, durations, onSelect, onSeek, onSplit, onDuplicate, onDelete, onMove, onDetach, onReorder, onMusicStart, onLayerStart, onAddText, onTrim, onGestureStart, onGestureEnd, busy }: {
  clips: TimelineClip[]; input: EditorInput; library: EditorLibraryShot[]; selection: EditorSelection; time: number; total: number; busy: boolean
  durations: Record<string,{duration:number}>
  onSelect: (selection: EditorSelection) => void; onSeek: (time: number) => void; onSplit: () => void
  onDuplicate: () => void; onDelete: () => void; onMove: (offset: number) => void; onDetach: () => void
  onReorder: (from: number, to: number) => void; onMusicStart: (index: number, start: number) => void
  onLayerStart:(index:number,start:number)=>void;onAddText:()=>void
  onTrim:(index:number,shot:EditorShot)=>void;onGestureStart:()=>void;onGestureEnd:(cancel?:boolean)=>void
}) {
  const [zoom, setZoom] = useState(65)
  const [snap, setSnap] = useState(true)
  const scroll=useRef<HTMLDivElement>(null)
  const [viewportWidth,setViewportWidth]=useState(650)
  useEffect(()=>{const el=scroll.current;if(!el)return;const measure=()=>{const css=getComputedStyle(el);setViewportWidth(el.clientWidth-parseFloat(css.paddingLeft)-parseFloat(css.paddingRight))};const observer=new ResizeObserver(measure);observer.observe(el);measure();return()=>observer.disconnect()},[])
  useEffect(()=>{const el=scroll.current;if(!el)return;const x=time*zoom;if(x<el.scrollLeft||x>el.scrollLeft+el.clientWidth-24)el.scrollLeft=Math.max(0,x-el.clientWidth*.35)},[time,zoom])
  const drag = useRef<number | null>(null)
  const musicDrag = useRef<{ index: number; x: number; start: number } | null>(null)
  const layerDrag = useRef<{ index:number; x:number; start:number }|null>(null)
  const trimDrag=useRef<{index:number;x:number;shot:EditorShot;source:number;edge:'start'|'end'}|null>(null)
  const width = Math.max(viewportWidth, (total + 2) * zoom)
  const magnitude=10**Math.floor(Math.log10(Math.max(.1,70/zoom)))
  const step=[1,2,5,10].find(v=>v*magnitude>=70/zoom)!*magnitude
  const ticks=Math.min(250,Math.ceil((total+2)/step))
  const selected = selection.kind === 'clip' ? clips[selection.index] : selection.kind==='music'?input.music?.[selection.index]:input.layers?.[selection.index]
  function seek(clientX: number, element: HTMLElement) {
    const value = (clientX-element.getBoundingClientRect().left) / zoom
    const boundaries = clips.flatMap(clip => [clip.start, clip.start+clip.duration])
    const nearest = boundaries.find(t => Math.abs(t-value)*zoom < 8)
    onSeek(Math.max(0, Math.min(total, snap && nearest !== undefined ? nearest : value)))
  }
  return <section className={styles.timeline} aria-label="ไทม์ไลน์ตัดต่อ">
    <div className={styles.tools}>
      <span className={styles.toolLabel}>ไทม์ไลน์</span>
      <Button size="sm" variant="outline" disabled={busy||!clips.length||(input.layers?.length??0)>=32} onClick={onAddText}><Type/>เพิ่มข้อความ</Button>
      <Button size="sm" variant="outline" disabled={busy || selection.kind !== 'clip' || !selected} onClick={onSplit}><Scissors />แบ่งคลิป <kbd>S</kbd></Button>
      <Button size="sm" variant="outline" disabled={busy || !selected} onClick={onDuplicate}><Copy />ทำซ้ำ</Button>
      <Button size="sm" variant="destructive" disabled={busy || !selected} onClick={onDelete}><Trash2 />ลบ</Button>
      <Button size="icon-sm" variant="ghost" aria-label="เลื่อนคลิปไปซ้าย" disabled={busy || selection.kind !== 'clip' || selection.index <= 0} onClick={() => onMove(-1)}><ArrowLeft /></Button>
      <Button size="icon-sm" variant="ghost" aria-label="เลื่อนคลิปไปขวา" disabled={busy || selection.kind !== 'clip' || selection.index >= clips.length-1} onClick={() => onMove(1)}><ArrowRight /></Button>
      <Button size="sm" variant="ghost" disabled={busy || selection.kind !== 'clip' || !selected || (input.music?.length ?? 0) >= 10} onClick={onDetach}><Unplug />แยกเสียง</Button>
      <div className={styles.zoomTools}>
        <Button size="icon-sm" variant={snap ? 'secondary' : 'ghost'} aria-label="เปิดปิด Snap" aria-pressed={snap} onClick={() => setSnap(!snap)}><Magnet /></Button>
        <Button size="icon-sm" variant="ghost" aria-label="ย่อไทม์ไลน์" onClick={() => setZoom(z => Math.max(.01,z/1.4))}><ZoomOut /></Button>
        <Button size="icon-sm" variant="ghost" aria-label="ขยายไทม์ไลน์" onClick={() => setZoom(z => Math.min(240,z*1.4))}><ZoomIn /></Button>
        <Button size="icon-sm" variant="ghost" aria-label="ซูมพอดีทั้งงาน" title="ซูมให้เห็นทั้งงาน" onClick={()=>{setZoom(fitTimelineZoom(viewportWidth,total));if(scroll.current)scroll.current.scrollLeft=0}}><Scan/></Button>
      </div>
    </div>
    <div className={styles.timelineScroll} ref={scroll}>
      <div className={styles.timelineCanvas} style={{ width }}>
        <div className={styles.ruler} role="slider" tabIndex={0} aria-label="ตำแหน่งเล่นบนไทม์ไลน์" aria-valuemin={0} aria-valuemax={total} aria-valuenow={Math.min(time,total)}
          onKeyDown={e => { if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault();e.stopPropagation();onSeek(stepFrame(time,e.key==='ArrowRight'?1:-1,input.fps??30,total)) } }}
          onPointerDown={e => { e.currentTarget.setPointerCapture(e.pointerId); seek(e.clientX,e.currentTarget) }}
          onPointerMove={e => { if (e.buttons === 1) seek(e.clientX,e.currentTarget) }}>
          {Array.from({ length: ticks+1 }, (_, i) => <span key={i} style={{ left: i*step*zoom }}>{formatTime(i*step)}</span>)}
        </div>
        <div className={styles.layerLanes}>
          {[...(input.layers??[])].map((layer,index)=>({layer,index})).reverse().map(({layer,index})=>{
            const end=layerEnd(layer,layer.kind==='video'?(durations[layer.path]?.duration??5):0,total)
            return <div className={styles.layerLane} key={layer.id}>
              <button type="button" className={styles.layerLaneLabel} aria-label={`เลือกเลเยอร์ ${index+1}`} onClick={()=>onSelect({kind:'layer',index})}>{layer.kind==='text'?<Type size={12}/>:<Layers size={12}/>}L{index+1}{!layer.enabled?' · ซ่อน':''}</button>
              <button type="button" disabled={busy} className={`${styles.layerClip} ${layer.kind==='text'?styles.textLayerClip:''} ${selection.kind==='layer'&&selection.index===index?styles.layerClipSelected:''}`}
                aria-label={`แทร็กเลเยอร์ ${index+1}`} aria-pressed={selection.kind==='layer'&&selection.index===index}
                style={{left:layer.start*zoom,width:Math.max(8,Math.max(0,end-layer.start)*zoom),opacity:layer.enabled?1:.45}}
                onClick={()=>onSelect({kind:'layer',index})}
                onPointerDown={e=>{onGestureStart();e.currentTarget.setPointerCapture(e.pointerId);layerDrag.current={index,x:e.clientX,start:layer.start};onSelect({kind:'layer',index})}}
                onPointerMove={e=>{const d=layerDrag.current;if(!d)return;const raw=Math.max(0,d.start+(e.clientX-d.x)/zoom);const nearest=snap?clips.map(c=>c.start).find(t=>Math.abs(t-raw)*zoom<8):undefined;onLayerStart(d.index,nearest??Math.round(raw*100)/100)}}
                onPointerUp={()=>{layerDrag.current=null;onGestureEnd()}} onPointerCancel={()=>{layerDrag.current=null;onGestureEnd(true)}} onLostPointerCapture={()=>{if(layerDrag.current){layerDrag.current=null;onGestureEnd()}}}>
                {layer.kind==='text'?<Type size={13}/>:<Layers size={13}/>}<span>{layer.label||'เลเยอร์'}{layer.kind==='text'?` · ${layer.text.slice(0,50)}`:''}</span>
              </button>
            </div>
          })}
        </div>
        <div className={styles.videoLane}>
          {!clips.length ? <p className={styles.emptyTimeline}>เพิ่มคลิปเพื่อเริ่มตัดต่อ · ลากคลิปบนไทม์ไลน์เพื่อจัดลำดับ</p> : null}
          {clips.map((clip,index) => {
            const thumbnail = library.find(s => s.videoPath === clip.shot.path)?.thumbnailPath
            return <div key={`${index}-${clip.shot.path}`} className={`${styles.timelineClip} ${selection.kind==='clip' && selection.index===index ? styles.clipSelected : ''}`}
              style={{ left: clip.start*zoom, width: Math.max(4,clip.duration*zoom), backgroundImage: thumbnail ? `linear-gradient(0deg,rgba(0,0,0,.8),transparent),url("${getMediaUrl(thumbnail)}")` : undefined }}
              draggable={!busy} onDragStart={e => {if(trimDrag.current){e.preventDefault();return}drag.current=index}} onDragEnd={() => { drag.current = null }}
              onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); if (drag.current !== null) onReorder(drag.current,index); drag.current=null }}>
              <button type="button" disabled={busy} className={styles.timelineClipBody} aria-label={`เลือกคลิป ${index+1}`} aria-pressed={selection.kind==='clip'&&selection.index===index} onClick={()=>{onSelect({kind:'clip',index});onSeek(clip.start)}}>
              <EditorWaveformView path={clip.shot.path} clip={clip.shot} length={clip.duration}/>
              <span className={styles.clipName}>{index+1}. {clip.shot.label || 'คลิป'}</span><span className={styles.clipDuration}>{formatTime(clip.duration)}{clip.shot.speed && clip.shot.speed !== 1 ? ` · ${clip.shot.speed}×` : ''}</span>
              {clip.shot.muted?<VolumeX size={12} className={styles.clipVolume}/>:<Volume2 size={12} className={styles.clipVolume} />}
              </button>
              {(['start','end'] as const).map(edge=><button type="button" key={edge} disabled={busy} className={`${styles.trimHandle} ${edge==='start'?styles.trimStart:styles.trimEnd}`}
                aria-label={`${edge==='start'?'ตัดหัว':'ตัดท้าย'}คลิป ${index+1}`} title="ลากเพื่อตัด หรือใช้ปุ่มลูกศรปรับทีละเฟรม"
                onDragStart={e=>e.preventDefault()}
                onKeyDown={e=>{if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();e.stopPropagation();onTrim(index,trimClipEdge(clip.shot,edge,(e.key==='ArrowRight'?1:-1)/(input.fps??30),clip.sourceDuration,input.fps??30))}}}
                onPointerDown={e=>{e.preventDefault();e.stopPropagation();onGestureStart();onSelect({kind:'clip',index});e.currentTarget.setPointerCapture(e.pointerId);trimDrag.current={index,x:e.clientX,shot:clip.shot,source:clip.sourceDuration,edge}}}
                onPointerMove={e=>{const d=trimDrag.current;if(d)onTrim(d.index,trimClipEdge(d.shot,d.edge,(e.clientX-d.x)/zoom,d.source,input.fps??30))}}
                onPointerUp={()=>{trimDrag.current=null;onGestureEnd()}} onPointerCancel={()=>{trimDrag.current=null;onGestureEnd(true)}} onLostPointerCapture={()=>{if(trimDrag.current){trimDrag.current=null;onGestureEnd()}}}/>) }
            </div>
          })}
          {input.end_card ? <div className={styles.endCardBlock} style={{ left: clips.reduce((s,c)=>s+c.duration,0)*zoom, width: input.end_card.duration*zoom }}>ภาพปิดท้าย<br />{formatTime(input.end_card.duration)}</div> : null}
        </div>
        <div className={styles.musicLane}>
          <span className={styles.laneLabel}><Music2 size={12} />เสียง / เพลงประกอบ</span>
          {(input.music ?? []).map((track,index) => <button type="button" key={index} disabled={busy} className={`${styles.musicClip} ${selection.kind==='music' && selection.index===index ? styles.musicSelected : ''}`}
            aria-label={`เลือกเสียง ${index+1}`} style={{ left: track.start*zoom, top: 22+index*34, width: Math.max(4,Math.max(0,track.loop?total-track.start:Math.min(total-track.start,clipDuration(track,durations[track.path]?.duration??5)))*zoom) }}
            onClick={() => onSelect({kind:'music',index})}
            onPointerDown={e => {onGestureStart();e.currentTarget.setPointerCapture(e.pointerId);musicDrag.current={index,x:e.clientX,start:track.start}}}
            onPointerUp={()=>{musicDrag.current=null;onGestureEnd()}} onPointerCancel={()=>{musicDrag.current=null;onGestureEnd(true)}} onLostPointerCapture={()=>{if(musicDrag.current){musicDrag.current=null;onGestureEnd()}}}
            onPointerMove={e => { const d=musicDrag.current; if (!d) return; const raw=Math.max(0,d.start+(e.clientX-d.x)/zoom); const target=snap ? clips.map(c=>c.start).find(t=>Math.abs(t-raw)*zoom<8) : undefined; onMusicStart(d.index,target ?? Math.round(raw*100)/100) }}><EditorWaveformView path={track.path} clip={track} length={Math.max(0,track.loop?total-track.start:Math.min(total-track.start,clipDuration(track,durations[track.path]?.duration??5)))} loop={track.loop}/>{track.muted?<VolumeX size={13}/>:<Music2 size={13} />}<span>{track.label || 'แทร็กเสียง'}{track.loop ? ' · วนซ้ำ' : ''}</span></button>)}
          <div style={{ height: Math.max(60,(input.music?.length ?? 0)*34+26) }} />
        </div>
        <div className={styles.playhead} style={{ left: time*zoom }}><span /></div>
      </div>
    </div>
    <div className={styles.timelineFooter}><span>{clips.length} คลิป · {formatTime(total)} · {input.fps ?? 30} fps</span><span>ลากเพื่อเรียงคลิป · คลิกไม้บรรทัดเพื่อเลื่อนเวลา</span></div>
  </section>
}
