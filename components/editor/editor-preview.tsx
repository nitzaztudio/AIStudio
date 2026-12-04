'use client'

import { useCallback, useEffect, useId, useRef, useState } from 'react'
import { Film, Maximize2, Pause, Play, SkipBack, SkipForward, ChevronLeft, ChevronRight } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { getMediaUrl } from '@/lib/backend'
import { editorAudioUrl, editorCardUrl, type EditorInput, type EditorShot } from '@/lib/editor'
import { clipStart, clipEnd, clipSpeed, fadeLevel, fullCrop, formatTime } from '@/lib/editor-timeline'
import { needsPlaybackSeek, playbackPosition, playbackPadding, type PlaybackStamp } from '@/lib/editor-playback'
import { colorMatrix, isNeutralColor } from '@/lib/editor-color'
import styles from './editor-workspace.module.css'
import { EditorLayerPreview } from './editor-layer-preview'
import type { EditorLayer } from '@/lib/editor'
import { stepFrame } from '@/lib/editor-finishing'

export interface TimelineClip { shot: EditorShot; start: number; duration: number; sourceDuration: number }

function MusicPreview({ track, time, playing, master, duration, total, onDuration, seekRevision, getPlaybackTime }: {
  track: NonNullable<EditorInput['music']>[number]; time: number; playing: boolean; master: number
  duration: number; total: number; onDuration: (path: string, duration: number, width?: number, height?: number) => void
  seekRevision: number
  getPlaybackTime: () => number
}) {
  const ref = useRef<HTMLAudioElement>(null)
  const previousCycle = useRef<number | null>(null)
  const previousSeek = useRef<number | null>(null)
  useEffect(() => {
    const audio = ref.current
    if (!audio || !duration) return
    const speed = track.speed ?? 1, start = track.trim_start ?? 0
    const length = ((track.trim_end ?? duration) - start) / speed
    const explicitSeek = previousSeek.current !== seekRevision
    const cursor = playing && !explicitSeek ? getPlaybackTime() : time
    const elapsed = cursor - track.start
    const cycle = length > 0 ? Math.floor(Math.max(0,elapsed)/length) : 0
    const outputLength = track.loop ? total-track.start : Math.min(length,total-track.start)
    const active = elapsed >= 0 && elapsed < outputLength && length > 0
    const local = track.loop ? ((Math.max(0, elapsed) % length) * speed + start) : Math.max(0, elapsed) * speed + start
    const fade = fadeLevel(track,elapsed,outputLength)
    audio.volume = track.muted?0:Math.min(1, Math.max(0, track.volume * master * fade))
    if (audio.playbackRate !== speed) audio.playbackRate = speed
    if (active && (previousCycle.current !== cycle || explicitSeek || Math.abs(audio.currentTime - local)/speed > (playing ? .3 : .001))) audio.currentTime = local
    previousCycle.current = cycle
    previousSeek.current = seekRevision
    if (active && playing) { if(audio.paused) void audio.play().catch(() => {}) }
    else audio.pause()
  }, [track, time, playing, master, duration, total, seekRevision, getPlaybackTime])
  return <audio ref={ref} src={editorAudioUrl(track.path)} preload="metadata" onLoadedMetadata={e => onDuration(track.path, e.currentTarget.duration)} />
}

export function EditorPreview({ input, clips, time, total, playing, onPlaying, onSeek, onProgress, seekRevision, onMetadata, durations, cropEditing, onCrop, selectedLayerId, onSelectLayer, onLayer, layerFonts, onGestureStart, onGestureEnd }: {
  input: EditorInput; clips: TimelineClip[]; time: number; total: number; playing: boolean
  onPlaying: (value: boolean) => void; onSeek: (time: number) => void
  onProgress: (time: number) => void; seekRevision: number
  onMetadata: (path: string, duration: number, width?: number, height?: number) => void
  durations: Record<string, { duration: number; width?: number; height?: number }>
  onGestureStart:()=>void;onGestureEnd:(cancel?:boolean)=>void
  cropEditing: boolean; onCrop: (crop: typeof fullCrop) => void
  selectedLayerId?: string; onSelectLayer: (id:string)=>void; onLayer:(layer:EditorLayer)=>void
  layerFonts?: import('@/lib/editor').EditorCapabilities['layer_fonts']
}) {
  const video = useRef<HTMLVideoElement>(null)
  const colorId = `editor-color-${useId().replace(/:/g,'')}`
  const stage = useRef<HTMLDivElement>(null)
  const [mediaError, setMediaError] = useState(false)
  const [buffering, setBuffering] = useState(false)
  const synchronization = useRef<{element: HTMLVideoElement; stamp: PlaybackStamp} | null>(null)
  const padding = useRef<{key:string;elapsed:number;updated:number}|null>(null)
  const [stageSize, setStageSize] = useState({width: 0, height: 0})
  useEffect(() => {
    const element = stage.current
    if (!element) return
    const observer = new ResizeObserver(entries => {
      const rect = entries[0].contentRect
      setStageSize({width: rect.width, height: rect.height})
    })
    observer.observe(element)
    return () => observer.disconnect()
  }, [])
  const activeIndex = clips.findIndex((clip, i) => time >= clip.start && (time < clip.start + clip.duration || i === clips.length - 1))
  const active = clips[activeIndex]
  const videoEnd = clips.reduce((sum, item) => sum + item.duration, 0)
  const isCard = Boolean(input.end_card && time >= videoEnd)
  const shot = active?.shot
  const clipIdentity = shot ? `${activeIndex}:${shot.path}:${clipStart(shot)}:${clipEnd(shot,active.sourceDuration)}:${clipSpeed(shot)}` : ''
  const clock = useRef({ time, onProgress, onPlaying, total, active, isCard, clipIdentity, seekRevision })
  useEffect(() => { clock.current = { time, onProgress, onPlaying, total, active, isCard, clipIdentity, seekRevision } }, [time, onProgress, onPlaying, total, active, isCard, clipIdentity, seekRevision])
  const getPlaybackTime = useCallback(() => {
    const current=clock.current, clip=current.active, element=video.current
    if(current.isCard || !clip || !element)return current.time
    const bounds={start:clip.start,duration:clip.duration,sourceStart:clipStart(clip.shot),sourceEnd:clipEnd(clip.shot,clip.sourceDuration),speed:clipSpeed(clip.shot)}
    return playbackPosition(bounds,element) ?? current.time
  },[])
  useEffect(() => {
    if (!playing) return
    let lastPublished = performance.now()
    if(padding.current)padding.current.updated=lastPublished
    let frame = 0
    const tick = (now: number) => {
      const current = clock.current, clip = current.active, element = video.current
      if(current.total <= 0) { current.onPlaying(false); return }
      let next: number | null = null
      if (current.isCard) next = current.time + (now-lastPublished)/1000
      else if (clip && element) {
        const bounds={start:clip.start,duration:clip.duration,sourceStart:clipStart(clip.shot),sourceEnd:clipEnd(clip.shot,clip.sourceDuration),speed:clipSpeed(clip.shot)}
        next = playbackPosition(bounds,element)
        if(element.ended||element.currentTime>=bounds.sourceEnd-.001) {
          const remainder=playbackPadding(bounds), key=`${current.clipIdentity}:${current.seekRevision}`
          if(remainder>.00001) {
            if(padding.current?.key!==key)padding.current={key,elapsed:Math.max(0,(element.currentTime-bounds.sourceEnd)/bounds.speed,current.time-(bounds.start+bounds.duration-remainder)),updated:now}
            else {padding.current.elapsed+=(now-padding.current.updated)/1000;padding.current.updated=now}
            next=bounds.start+bounds.duration-remainder+Math.min(remainder,padding.current.elapsed)
            if(padding.current.elapsed<remainder)element.pause()
          } else next=bounds.start+bounds.duration
        }
      }
      const boundary = !current.isCard && clip ? clip.start+clip.duration : current.total
      if (next !== null && (now-lastPublished >= 100 || next >= boundary)) {
        current.onProgress(Math.min(next,current.total))
        lastPublished = now
        if(next >= current.total) { current.onPlaying(false); return }
      }
      frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [playing])
  const local = active ? Math.max(0, time - active.start) : 0
  const crop = shot?.crop ?? fullCrop
  const fade = shot ? fadeLevel(shot,local,active.duration) : 1
  const nativeRatio = shot && durations[shot.path]?.width ? durations[shot.path].width! / durations[shot.path].height! : 16/9
  const firstRatio = clips[0] && durations[clips[0].shot.path]?.width ? durations[clips[0].shot.path].width! / durations[clips[0].shot.path].height! : nativeRatio
  const outputRatio = input.aspect_ratio && input.aspect_ratio !== 'original' ? Number(input.aspect_ratio.split(':')[0]) / Number(input.aspect_ratio.split(':')[1]) : firstRatio
  const frameWidth = Math.min(stageSize.width, stageSize.height * outputRatio)
  const frameHeight = frameWidth / outputRatio
  const contentRatio = nativeRatio * (cropEditing ? 1 : crop.width / crop.height)
  const contentWidth = Math.min(frameWidth, frameHeight * contentRatio)
  const contentHeight = contentWidth / contentRatio

  useEffect(() => {
    const element = video.current
    if (!element || !shot || isCard) return
    const end = clipEnd(shot,active.sourceDuration)
    const sourceTime = Math.min(Math.max(clipStart(shot),end-.001),clipStart(shot) + local * clipSpeed(shot))
    const nextStamp = {clip:clipIdentity,revision:seekRevision,path:shot.path,sourceStart:clipStart(shot),sourceEnd:end}
    const previous = synchronization.current?.element === element ? synchronization.current.stamp : null
    if (element.readyState) {
      if (needsPlaybackSeek(previous,nextStamp,element.currentTime,sourceTime)) {padding.current=null;element.currentTime = sourceTime}
      synchronization.current = {element,stamp:nextStamp}
    }
    if(element.playbackRate !== clipSpeed(shot)) element.playbackRate = clipSpeed(shot)
    element.volume = shot.muted?0:Math.min(1, Math.max(0, shot.volume * input.master_volume * fade))
    if (playing && !cropEditing && clipStart(shot)+local*clipSpeed(shot)<end && padding.current?.key!==`${clipIdentity}:${seekRevision}`) {
      if (element.paused) void element.play().catch(error => { if (error.name !== 'AbortError') onPlaying(false) })
    }
    else element.pause()
  }, [shot, active, local, input.master_volume, playing, fade, isCard, cropEditing, onPlaying, seekRevision, clipIdentity])

  const cropDrag = useRef<{ x: number; y: number; crop: typeof fullCrop } | null>(null)
  return <section className={styles.preview} aria-label="จอพรีวิว">
    <svg width="0" height="0" aria-hidden="true" focusable="false" style={{position:'absolute',pointerEvents:'none'}}>
      <defs><filter id={colorId} colorInterpolationFilters="sRGB" x="0" y="0" width="100%" height="100%">
        <feColorMatrix type="matrix" values={colorMatrix(shot?.color).join(' ')}/>
      </filter></defs>
    </svg>
    <div className={styles.previewStage} ref={stage}>
      {!shot && !isCard ? <div className={styles.emptyPreview}><Film size={42} /><strong>เริ่มเรื่องราวของคุณ</strong><span>เพิ่มคลิปจากคลังด้านซ้าย แล้วเลือกบนไทม์ไลน์</span></div> : <div className={styles.outputFrame} style={{ width: frameWidth, height: frameHeight }}>
        {isCard && input.end_card ? /* eslint-disable-next-line @next/next/no-img-element -- local uploaded media */
          <img src={editorCardUrl(input.end_card.image)} alt="ภาพปิดท้าย" className={styles.cardPreview} /> : shot ? <div className={styles.cropFrame} style={{ width: contentWidth, height: contentHeight, opacity: fade }}>
          <video key={shot.path} ref={video} src={getMediaUrl(shot.path) || undefined} playsInline preload="auto"
            aria-label={`พรีวิว ${shot.label || 'คลิปที่เลือก'}`} style={cropEditing ? { width: '100%', height: '100%', objectFit: 'contain',filter:isNeutralColor(shot.color)?'none':`url(#${colorId})` } : { filter:isNeutralColor(shot.color)?'none':`url(#${colorId})`,position: 'absolute', width: `${100/crop.width}%`, height: `${100/crop.height}%`, maxWidth: 'none', left: `${-crop.x/crop.width*100}%`, top: `${-crop.y/crop.height*100}%`, objectFit: 'fill' }}
            onLoadedMetadata={e => { const v = e.currentTarget; onMetadata(shot.path, v.duration, v.videoWidth, v.videoHeight); const target = Math.min(clipEnd(shot,v.duration)-.001,clipStart(shot) + local*clipSpeed(shot)); if(Math.abs(v.currentTime-target)>.001)v.currentTime=target; synchronization.current={element:v,stamp:{clip:clipIdentity,revision:seekRevision,path:shot.path,sourceStart:clipStart(shot),sourceEnd:clipEnd(shot,v.duration)}}; v.playbackRate = clipSpeed(shot); setMediaError(false); if (playing) void v.play().catch(error => { if(error.name !== 'AbortError')onPlaying(false) }) }}
            onWaiting={()=>setBuffering(true)} onSeeking={()=>setBuffering(true)} onPlaying={()=>setBuffering(false)} onSeeked={()=>setBuffering(false)}
            onError={() => { setMediaError(true); onPlaying(false) }} />
          {cropEditing ? <div className={styles.cropOverlay} role="button" tabIndex={0} aria-label="ลากกรอบครอป หรือใช้แถบปรับใน Inspector"
            style={{ left: `${crop.x*100}%`, top: `${crop.y*100}%`, width: `${crop.width*100}%`, height: `${crop.height*100}%` }}
            onPointerDown={e => { onGestureStart();e.currentTarget.setPointerCapture(e.pointerId); cropDrag.current = { x: e.clientX, y: e.clientY, crop } }}
            onPointerMove={e => { const drag = cropDrag.current; if (!drag) return; const rect = e.currentTarget.parentElement!.getBoundingClientRect(); onCrop({ ...drag.crop, x: Math.max(0,Math.min(1-drag.crop.width,drag.crop.x+(e.clientX-drag.x)/rect.width)), y: Math.max(0,Math.min(1-drag.crop.height,drag.crop.y+(e.clientY-drag.y)/rect.height)) }) }}
            onPointerUp={() => { cropDrag.current = null;onGestureEnd() }} onPointerCancel={() => { cropDrag.current = null;onGestureEnd(true) }} onLostPointerCapture={()=>{if(cropDrag.current){cropDrag.current=null;onGestureEnd()}}}><span>ลากเพื่อจัดกรอบ</span></div> : null}
        </div> : null}
        {!cropEditing?<EditorLayerPreview onGestureStart={onGestureStart} onGestureEnd={onGestureEnd} layers={input.layers??[]} time={time} total={total} playing={playing&&(!buffering||isCard)} seekRevision={seekRevision} width={frameWidth} height={frameHeight} master={input.master_volume} durations={durations} selectedId={selectedLayerId} onSelect={onSelectLayer} onChange={onLayer} onMetadata={onMetadata} fonts={layerFonts}/>:null}
      </div>}
      {mediaError ? <p role="alert" className={styles.previewError}>เปิดคลิปไม่ได้ กรุณาตรวจสอบไฟล์ต้นฉบับและการเชื่อมต่อ Backend</p> : null}
      {!cropEditing && input.burn_subtitles ? <p className={styles.subtitleOverlay}>{input.subtitles.find(s => s.start <= time && time < s.end)?.text}</p> : null}
    </div>
    <div className={styles.transport}>
      <Button variant="ghost" size="icon" aria-label="คลิปก่อนหน้า" disabled={!clips.length} onClick={() => onSeek(clips[Math.max(0,activeIndex-1)]?.start || 0)}><SkipBack /></Button>
      <Button variant="ghost" size="icon-sm" aria-label="ย้อนหนึ่งเฟรม" disabled={!clips.length||time<=0} onClick={()=>{onPlaying(false);onSeek(stepFrame(time,-1,input.fps??30,total))}}><ChevronLeft/></Button>
      <Button size="icon-lg" aria-label={playing ? 'หยุดเล่น' : 'เล่นพรีวิว'} disabled={!clips.length} onClick={() => { if (time >= total) onSeek(0); onPlaying(!playing) }}>{playing ? <Pause /> : <Play />}</Button>
      <Button variant="ghost" size="icon" aria-label="คลิปถัดไป" disabled={!clips.length} onClick={() => onSeek(clips[Math.min(clips.length-1,activeIndex+1)]?.start || 0)}><SkipForward /></Button>
      <Button variant="ghost" size="icon-sm" aria-label="เดินหน้าหนึ่งเฟรม" disabled={!clips.length||time>=total} onClick={()=>{onPlaying(false);onSeek(stepFrame(time,1,input.fps??30,total))}}><ChevronRight/></Button>
      <span className={styles.time}><b>{formatTime(time)}</b> / {formatTime(total)} <small aria-label="เฟรมปัจจุบัน">{Math.round(time*(input.fps??30))}f · {input.fps??30}fps</small></span>
      <span className={styles.previewHint}>{playing&&buffering&&!isCard?'กำลังโหลดคลิป…':'Space เล่น · S แบ่งคลิป · Del ลบ'}</span>
      <Button variant="ghost" size="icon" aria-label="พรีวิวเต็มจอ" onClick={() => { if (stage.current?.requestFullscreen) void stage.current.requestFullscreen().catch(() => {}) }}><Maximize2 /></Button>
    </div>
    {(input.music ?? []).map((track, index) => <MusicPreview key={`${index}-${track.path}`} track={track} time={time} playing={playing && (!buffering||isCard)} master={input.master_volume} duration={durations[track.path]?.duration || 0} total={total} onDuration={onMetadata} seekRevision={seekRevision} getPlaybackTime={getPlaybackTime} />)}
  </section>
}
