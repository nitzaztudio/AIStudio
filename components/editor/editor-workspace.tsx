'use client'

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Check, Copy, Download, Film, FolderOpen, LoaderCircle, Maximize2, Music2, Plus, Redo2, RefreshCw, Save, Scissors, Search, Trash2, Undo2 } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { getMediaUrl } from '@/lib/backend'
import { editorStatus, extractEditorAudio, uploadEditorAudio, uploadEditorCard, type EditorCapabilities, type EditorDraft, type EditorInput, type EditorLibraryShot, type EditorProject } from '@/lib/editor'
import { timelineDuration, splitClip, removeClipRange, formatTime } from '@/lib/editor-timeline'
import { EditorPreview, type TimelineClip } from './editor-preview'
import { EditorTimeline, type EditorSelection } from './editor-timeline'
import { EditorInspector } from './editor-inspector'
import styles from './editor-workspace.module.css'

export interface WorkspaceProps {
  input: EditorInput; id?: string; dirty: boolean; drafts: EditorDraft[]; caps: EditorCapabilities | null
  shots: EditorLibraryShot[]; projects: EditorProject[]; busy: boolean; loading: boolean; error: string; libraryError: string; active: boolean
  onUpdate: (value: Partial<EditorInput>, timeline?: boolean) => void
  onSave: () => void; onNew: () => void; onLoad: (id: string) => void; onCopy: () => void; onDeleteDraft: () => void
  onRefresh: () => void; onSubmit: (kind: 'transcribe'|'export') => void
  onUndo: () => void; onRedo: () => void; canUndo: boolean; canRedo: boolean
  onPerform: (fn: () => Promise<void>) => void; onCaps: (caps: EditorCapabilities) => void
}

export function EditorWorkspace(props: WorkspaceProps) {
  const {input, shots, onUpdate, busy} = props
  const [filter, setFilter] = useState('')
  const [search, setSearch] = useState('')
  const [libraryTab, setLibraryTab] = useState('video')
  const [selection, setSelection] = useState<EditorSelection>({kind:'clip',index:0})
  const [time, setTime] = useState(0)
  const playbackCursor = useRef(0)
  const [seekRevision, setSeekRevision] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [cropEditing, setCropEditing] = useState(false)
  const [durations, setDurations] = useState<Record<string,{duration:number;width?:number;height?:number}>>({})
  const root = useRef<HTMLDivElement>(null)
  const onMetadata = useCallback((path:string,duration:number,width?:number,height?:number) => {
    if (!Number.isFinite(duration) || duration <= 0) return
    setDurations(all => {
      const prior=all[path]
      if (prior?.duration===duration && (!width || prior.width===width)) return all
      return {...all,[path]:{duration,width:width??prior?.width,height:height??prior?.height}}
    })
  },[])
  const sourceDuration=useCallback((path:string) => durations[path]?.duration ?? shots.find(s=>s.videoPath===path)?.duration ?? 5,[durations,shots])
  const clips=useMemo(()=>input.shots.reduce<TimelineClip[]>((all,shot)=>{
    const previous=all[all.length-1]
    return [...all,{shot,start:previous?previous.start+previous.duration:0,duration:timelineDuration(shot,sourceDuration(shot.path),input.fps??30),sourceDuration:sourceDuration(shot.path)}]
  },[]),[input.shots,input.fps,sourceDuration])
  const position=clips.reduce((sum,clip)=>sum+clip.duration,0)
  const total=position+(input.end_card?.duration??0)
  const selectedShot=selection.kind==='clip' ? input.shots[selection.index] : undefined
  const selectedMusic=selection.kind==='music' ? input.music?.[selection.index] : undefined
  const selected=selectedShot??selectedMusic
  const visible=useMemo(()=>shots.filter(s=>(!filter||s.projectId===filter)&&s.prompt.toLowerCase().includes(search.toLowerCase())),[shots,filter,search])
  const seek=useCallback((value:number)=>{playbackCursor.current=Math.max(0,value);setTime(playbackCursor.current);setSeekRevision(revision=>revision+1)},[])
  const progress=useCallback((value:number)=>{playbackCursor.current=Math.max(0,value);setTime(playbackCursor.current)},[])

  function choose(next:EditorSelection) { setSelection(next);setCropEditing(false);setPlaying(false) }
  function modifyShot(changes:Partial<EditorInput['shots'][number]>,timeline=false) {
    if (!selectedShot || busy) return
    if(!('color' in changes))setPlaying(false)
    onUpdate({shots:input.shots.map((s,i)=>i===selection.index?{...s,...changes}:s)},timeline)
  }
  function replaceShots(next:EditorInput['shots'],index=selection.index) {
    if (next.length>100) {toast.error('เพิ่มได้สูงสุด 100 คลิป');return}
    setPlaying(false);setCropEditing(false)
    onUpdate({shots:next},true);setSelection({kind:'clip',index:Math.max(0,Math.min(next.length-1,index))})
  }
  function split() {
    if (!selectedShot) return
    const clip=clips[selection.index]
    const pieces=splitClip(selectedShot,time-clip.start,clip.sourceDuration)
    if(pieces.length<2){toast.info('เลื่อนเส้นเวลาไปยังตำแหน่งภายในคลิปที่ต้องการแบ่ง');return}
    replaceShots([...input.shots.slice(0,selection.index),...pieces,...input.shots.slice(selection.index+1)])
  }
  function duplicate() {
    if(selectedShot) replaceShots([...input.shots.slice(0,selection.index+1),{...selectedShot},...input.shots.slice(selection.index+1)],selection.index+1)
    else if(selectedMusic && (input.music?.length??0)<10) {onUpdate({music:[...input.music!,{...selectedMusic}]});setSelection({kind:'music',index:input.music!.length})}
  }
  function remove() {
    if(selectedShot) replaceShots(input.shots.filter((_,i)=>i!==selection.index),selection.index-1)
    else if(selectedMusic) {setPlaying(false);onUpdate({music:input.music!.filter((_,i)=>i!==selection.index)});setSelection({kind:'music',index:Math.max(0,selection.index-1)})}
  }
  function reorder(from:number,to:number) {
    if(from===to||to<0||to>=input.shots.length)return
    const next=[...input.shots];const [shot]=next.splice(from,1);next.splice(to,0,shot)
    replaceShots(next,to)
    seek(next.slice(0,to).reduce((sum,s)=>sum+timelineDuration(s,sourceDuration(s.path),input.fps??30),0))
  }
  function detach() {
    if(!selectedShot)return
    if((input.music?.length??0)>=10){toast.error('เพิ่มเสียงได้สูงสุด 10 แทร็ก');return}
    const {path,label,volume,trim_start,trim_end,speed,fade_in,fade_out}=selectedShot
    setPlaying(false)
    props.onPerform(async()=>{
      const audio=await extractEditorAudio(path)
      onMetadata(audio.path,audio.duration)
      onUpdate({shots:input.shots.map((s,i)=>i===selection.index?{...s,volume:0}:s),music:[...(input.music??[]),{path:audio.path,label:`เสียง · ${label}`.slice(0,300),volume,trim_start,trim_end,speed,fade_in,fade_out,start:clips[selection.index].start,loop:false}]})
      toast.success('แยกเสียงเป็นแทร็กบนไทม์ไลน์แล้ว')
    })
  }
  function uploadMusic(file:File) {
    if(file.size>100*1024*1024){toast.error('ไฟล์เสียงต้องไม่เกิน 100 MB');return}
    props.onPerform(async()=>{const uploaded=await uploadEditorAudio(file);onMetadata(uploaded.path,uploaded.duration);onUpdate({music:[...(input.music??[]),{path:uploaded.path,label:uploaded.label,volume:.3,start:0,loop:true}]});setLibraryTab('audio');setSelection({kind:'music',index:input.music?.length??0});toast.success('เพิ่มเพลงประกอบแล้ว')})
  }
  const actions=useRef({split,duplicate,remove,props,playing,time,total})
  useEffect(()=>{actions.current={split,duplicate,remove,props,playing,time,total}})
  useEffect(()=>{
    const handler=(e:KeyboardEvent)=>{
      const target=e.target as HTMLElement
      if(target.closest('input,textarea,select,[contenteditable="true"]')||e.altKey)return
      const a=actions.current
      if(a.props.busy)return
      if(e.ctrlKey||e.metaKey){
        if(e.key.toLowerCase()==='z'){e.preventDefault();if(e.shiftKey)a.props.onRedo();else a.props.onUndo()}
        if(e.key.toLowerCase()==='y'){e.preventDefault();a.props.onRedo()}
        if(e.key.toLowerCase()==='s'){e.preventDefault();a.props.onSave()}
        if(e.key.toLowerCase()==='d'){e.preventDefault();a.duplicate()}
        return
      }
      if(e.code==='Space'){e.preventDefault();if(playbackCursor.current>=a.total)seek(0);setPlaying(v=>!v)}
      if(e.key.toLowerCase()==='s'){e.preventDefault();a.split()}
      if(e.key==='Delete'||e.key==='Backspace'){e.preventDefault();a.remove()}
    }
    window.addEventListener('keydown',handler)
    return()=>window.removeEventListener('keydown',handler)
  },[seek])
  // Read duration/dimensions once per distinct source, including restored drafts.
  useEffect(()=>{
    const paths=[...new Set(input.shots.map(s=>s.path))]
    let cancelled=false
    const elements:HTMLVideoElement[]=[]
    for(const path of paths){
      if(durations[path]?.width)continue
      const element=document.createElement('video');elements.push(element);element.preload='metadata'
      element.onloadedmetadata=()=>{if(!cancelled)onMetadata(path,element.duration,element.videoWidth,element.videoHeight)}
      element.src=getMediaUrl(path)||''
    }
    return()=>{cancelled=true;for(const element of elements){element.removeAttribute('src');element.load()}}
  },[input.shots,durations,onMetadata])

  return <div ref={root} className={styles.workspace}>
    <header className={styles.header}>
      <div className={styles.brand}><span><Scissors size={22}/></span><div><strong>H3 <b>CUT</b></strong><small>ตัดต่อให้เรื่องราวเป็นของคุณ</small></div></div>
      <div className={styles.draftControls}><FolderOpen size={16}/><select aria-label="เปิดร่าง EP" value={props.id||''} disabled={busy} onChange={e=>{setPlaying(false);props.onLoad(e.target.value)}}><option value="">ร่างใหม่</option>{props.drafts.map(d=><option key={d.id} value={d.id}>{d.title}</option>)}</select><Button size="icon-sm" variant="ghost" aria-label="สร้างร่างใหม่" onClick={props.onNew} disabled={busy}><Plus/></Button><Button size="icon-sm" variant="destructive" aria-label="ลบร่าง EP" title={props.active?'รอให้งานเสร็จหรือยกเลิกงานก่อนลบร่าง':'ลบร่าง EP ที่เลือก'} disabled={busy||!props.id||props.active} onClick={()=>{setPlaying(false);props.onDeleteDraft()}}><Trash2/></Button></div>
      <span className={styles.saveStatus}>{props.dirty?<><span className={styles.unsavedDot}/>ยังไม่บันทึก</>:<><Check size={13}/> {props.id?'บันทึกแล้ว':'พร้อมตัดต่อ'}</>}</span>
      <div className={styles.headerActions}>
        <Button variant="outline" size="icon" aria-label="ย้อนกลับ" title="ย้อนกลับ (Ctrl+Z)" disabled={busy||!props.canUndo} onClick={()=>{setPlaying(false);props.onUndo()}}><Undo2/></Button>
        <Button variant="outline" size="icon" aria-label="ทำซ้ำการแก้ไข" title="ทำซ้ำ (Ctrl+Shift+Z)" disabled={busy||!props.canRedo} onClick={()=>{setPlaying(false);props.onRedo()}}><Redo2/></Button>
        <Button variant="outline" size="icon" aria-label="ทำสำเนาร่าง" disabled={busy} onClick={props.onCopy}><Copy/></Button>
        <Button variant="outline" disabled={busy} onClick={props.onSave}>{busy?<LoaderCircle className="animate-spin"/>:<Save/>}<span className={styles.optionalLabel}>บันทึก</span></Button>
        <select aria-label="เฟรมเรตส่งออก" disabled={busy} value={input.fps??30} onChange={e=>onUpdate({fps:Number(e.target.value) as EditorInput['fps']},true)}>{[24,25,30,60].map(fps=><option key={fps} value={fps}>{fps} fps</option>)}</select>
        <Button variant="ghost" size="icon" aria-label="เปิดพื้นที่ตัดต่อเต็มจอ" onClick={()=>{if(document.fullscreenElement)void document.exitFullscreen();else void root.current?.requestFullscreen().catch(()=>{})}}><Maximize2/></Button>
        <Button disabled={busy||!input.shots.length||!props.caps?.render_ready||props.caps?.tools_version!==3||props.active} onClick={()=>props.onSubmit('export')}><Download/>ส่งออกวิดีโอ</Button>
      </div>
    </header>
    {props.error?<div role="alert" className={styles.error}>{props.error}</div>:null}
    {props.active?<p role="status" className={styles.notice}>กำลังประมวลผลงานของร่างนี้ · ตรวจสถานะหรือยกเลิกได้ในรายการงานด้านล่าง</p>:null}
    {(!props.caps?.render_ready||props.caps?.tools_version!==3)?<div className={styles.notice}><span>{props.caps&&props.caps.tools_version!==3?'Backend ยังเป็นรุ่นเดิม กรุณาปิดโปรแกรมแล้วเปิดด้วย start.bat เพื่อใช้งานเครื่องมือตัดต่อใหม่':'ตรวจสอบ Backend และ FFmpeg ก่อนส่งออก'}</span><Button size="xs" variant="outline" disabled={busy} onClick={()=>props.onPerform(async()=>props.onCaps(await editorStatus()))}>ตรวจการเชื่อมต่ออีกครั้ง</Button></div>:null}
    <div className={styles.body}>
      <aside className={styles.library} aria-label="คลังสื่อ">
        <div className={styles.libraryTabs}><button type="button" aria-pressed={libraryTab==='video'} onClick={()=>setLibraryTab('video')}><Film size={15}/>คลิป ({shots.length})</button><button type="button" aria-pressed={libraryTab==='audio'} onClick={()=>setLibraryTab('audio')}><Music2 size={15}/>เสียง ({input.music?.length??0})</button></div>
        {libraryTab==='video'?<>
          <div className={styles.librarySearch}><Search size={15}/><Input aria-label="ค้นหา Shot" placeholder="ค้นหาคลิป…" value={search} onChange={e=>setSearch(e.target.value)}/></div>
          <div className={styles.libraryFilter}><select aria-label="กรองโปรเจกต์" value={filter} onChange={e=>setFilter(e.target.value)}><option value="">ทุกโปรเจกต์</option>{props.projects.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select><Button size="icon-sm" variant="ghost" aria-label="รีเฟรชคลังคลิป" disabled={props.loading} onClick={props.onRefresh}><RefreshCw className={props.loading?'animate-spin':''}/></Button></div>
          <div className={styles.libraryItems}>{props.libraryError?<p role="alert" className={styles.help}>{props.libraryError}</p>:null}{props.loading?<p className={styles.help}>กำลังโหลดคลังคลิป…</p>:null}
            {!props.loading&&!visible.length?<div className={styles.libraryEmpty}><Film size={28}/><p>ยังไม่มีคลิปในคลัง</p><span>สร้างวิดีโอให้เสร็จ แล้วกดรีเฟรชเพื่อเพิ่มมาตัดต่อ</span></div>:null}
            {visible.map(s=><article className={styles.mediaCard} key={s.id}>
              <div className={styles.mediaThumbnail}>{s.thumbnailPath?/* eslint-disable-next-line @next/next/no-img-element -- backend-hosted thumbnail */
                <img alt="" src={getMediaUrl(s.thumbnailPath)||undefined} loading="lazy"/>:<video src={getMediaUrl(s.videoPath)||undefined} preload="metadata" muted/>}<span>{s.duration?`${s.duration.toFixed(1)}s`:'วิดีโอ'}</span></div>
              <p title={s.prompt}>{s.prompt||'คลิปวิดีโอ'}</p><Button size="sm" variant="outline" disabled={busy||input.shots.length>=100} onClick={()=>{const index=input.shots.length;replaceShots([...input.shots,{path:s.videoPath!,label:s.prompt.slice(0,300),volume:1}],index);seek(position)}}><Plus/>เพิ่มคลิป</Button>
            </article>)}
          </div>
        </>:<div className={`${styles.libraryItems} ${styles.audioLibrary}`}><label className={styles.upload}><Plus size={18}/><span>เพิ่มเพลงประกอบ</span><input aria-label="เพิ่มเพลงจากคลัง" type="file" accept="audio/*,video/mp4,video/webm" disabled={busy||(input.music?.length??0)>=10} onChange={e=>{const f=e.target.files?.[0];e.target.value='';if(f)uploadMusic(f)}}/></label><p className={styles.help}>เลือกแทร็กเพื่อปรับเสียง ตัด และวนซ้ำ</p>{(input.music??[]).map((m,i)=><button type="button" className={styles.libraryAudio} key={i} onClick={()=>choose({kind:'music',index:i})}><Music2 size={24}/><span>{m.label||'เสียงประกอบ'}<small>เริ่ม {formatTime(m.start)} · {Math.round(m.volume*100)}%</small></span></button>)}</div>}
      </aside>
      <div className={styles.center}>
        <EditorPreview input={input} clips={clips} time={Math.min(time,total)} total={total} playing={playing} onPlaying={setPlaying} onSeek={seek} onProgress={progress} seekRevision={seekRevision} onMetadata={onMetadata} durations={durations} cropEditing={cropEditing && Boolean(selectedShot)} onCrop={crop=>modifyShot({crop})}/>
        <EditorTimeline clips={clips} input={input} library={shots} selection={selection} time={Math.min(time,total)} total={total} durations={durations} busy={busy} onSelect={choose} onSeek={value=>{setPlaying(false);setCropEditing(false);seek(value);const index=clips.findIndex(c=>value>=c.start&&value<c.start+c.duration);if(index>=0)setSelection({kind:'clip',index})}} onSplit={split} onDuplicate={duplicate} onDelete={remove} onMove={offset=>reorder(selection.index,selection.index+offset)} onDetach={detach} onReorder={reorder} onMusicStart={(index,start)=>onUpdate({music:input.music!.map((m,i)=>i===index?{...m,start}:m)})}/>
      </div>
      <EditorInspector input={input} selection={selection} duration={selected?sourceDuration(selected.path):0} dimensions={selected?durations[selected.path]:undefined} busy={busy} caps={props.caps} id={props.id} dirty={props.dirty} active={props.active} projects={props.projects} cropEditing={cropEditing} onCropEditing={value=>{if(value && selectedShot){seek(clips[selection.index].start);setPlaying(false)}setCropEditing(value)}} onUpdate={onUpdate} onShot={modifyShot} onMusic={changes=>onUpdate({music:input.music!.map((m,i)=>i===selection.index?{...m,...changes}:m)})} onRemoveRange={(from,to)=>{if(selectedShot)replaceShots([...input.shots.slice(0,selection.index),...removeClipRange(selectedShot,from,to,sourceDuration(selectedShot.path)),...input.shots.slice(selection.index+1)])}} onSubmit={props.onSubmit} onUploadMusic={uploadMusic} onUploadCard={file=>{if(file.size>10*1024*1024){toast.error('ภาพต้องไม่เกิน 10 MB');return}props.onPerform(async()=>{const card=await uploadEditorCard(file);onUpdate({end_card:{image:card.image,duration:input.end_card?.duration||5}})})}}/>
    </div>
    <footer className={styles.workspaceFooter}><span><span className={styles.readyDot}/>{props.caps?.render_ready?'พร้อมส่งออก':'กำลังรอ Backend'} · H.264 / AAC</span><span>Ctrl+S บันทึก · Ctrl+Z ย้อนกลับ · Ctrl+D ทำซ้ำคลิป</span></footer>
  </div>
}
