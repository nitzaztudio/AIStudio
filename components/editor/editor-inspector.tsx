'use client'

import { useState } from 'react'
import { Captions, Crop, Music2, Palette, RotateCcw, Settings2, SlidersHorizontal, Upload, X, Volume2, VolumeX } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { clipStart, clipEnd, clipDuration, fullCrop, formatTime } from '@/lib/editor-timeline'
import { editorCardUrl, editorSrtUrl, type EditorInput, type EditorShot, type EditorMusic, type EditorCapabilities, type EditorProject } from '@/lib/editor'
import type { EditorSelection } from './editor-timeline'
import { EditorColorPanel } from './editor-color-panel'
import { subtitleSrt } from '@/lib/editor-operations'
import { EXPORT_PRESETS } from '@/lib/editor-finishing'
import styles from './editor-workspace.module.css'

function Range({ label, value, min=0, max, step=.01, suffix='', onChange }: { label: string; value: number; min?: number; max: number; step?: number; suffix?: string; onChange: (value: number) => void }) {
  return <label className={styles.range}><span>{label}<output>{value.toFixed(step >= 1 ? 0 : 2)}{suffix}</output></span><input aria-label={label} type="range" min={min} max={max} step={step} value={Math.min(max,Math.max(min,value))} onChange={e => onChange(Number(e.target.value))} /></label>
}

function TimeInput({label,value,min,max,onCommit}:{label:string;value:number;min:number;max:number;onCommit:(value:number)=>void}) {
  return <Input key={value} aria-label={label} type="number" min={min} max={max} step="any" defaultValue={Number(value.toFixed(3))}
    onKeyDown={e=>{if(e.key==='Enter')e.currentTarget.blur()}}
    onBlur={e=>{const typed=e.currentTarget.value;const number=Number(typed);if(!typed||!Number.isFinite(number)){e.currentTarget.value=String(Number(value.toFixed(3)));return}const next=Math.max(min,Math.min(max,number));if(Math.abs(next-value)>.0005)onCommit(next);else e.currentTarget.value=String(Number(value.toFixed(3)))}}/>
}

export function EditorInspector({ input, selection, duration, dimensions, busy, caps, id, dirty, active, projects, cropEditing, onCropEditing, onUpdate, onShot, onMusic, onRemoveRange, onSubmit, onUploadCard, onUploadMusic }: {
  input: EditorInput; selection: EditorSelection; duration: number; dimensions?: {width?:number;height?:number}
  busy: boolean; caps: EditorCapabilities | null; id?: string; dirty: boolean; active: boolean; projects: EditorProject[]
  cropEditing: boolean; onCropEditing: (value: boolean) => void
  onUpdate: (value: Partial<EditorInput>, timeline?: boolean) => void; onShot: (value: Partial<EditorShot>, timeline?: boolean) => void
  onMusic: (value: Partial<EditorMusic>) => void; onRemoveRange: (from: number, to: number) => void
  onSubmit: (kind: 'transcribe'|'export') => void; onUploadCard: (file: File) => void; onUploadMusic: (file: File) => void
}) {
  const [tab, setTab] = useState('clip')
  const [range, setRange] = useState({from:0,to:1})
  const shot = selection.kind === 'clip' ? input.shots[selection.index] : undefined
  const music = selection.kind === 'music' ? input.music?.[selection.index] : undefined
  const clip = shot ?? music
  const crop = shot?.crop ?? fullCrop
  function cropPreset(ratio: number) {
    const native = dimensions?.width && dimensions.height ? dimensions.width/dimensions.height : 16/9
    const width = Math.min(1,ratio/native), height = Math.min(1,native/ratio)
    onShot({ crop: { x:(1-width)/2, y:(1-height)/2, width,height } })
  }
  return <aside className={styles.inspector} aria-label="Inspector ปรับค่าตัดต่อ">
    <div className={styles.inspectorTabs} role="tablist" aria-label="เครื่องมือปรับค่า">
      {[['clip','คลิป',SlidersHorizontal],['color','สี',Palette],['sound','เสียง',Music2],['subtitles','ซับ',Captions],['settings','ส่งออก',Settings2]].map(([key,label,Icon]) => {
        const Component=Icon as typeof SlidersHorizontal
        return <button type="button" key={String(key)} role="tab" id={`editor-tab-${key}`} aria-controls="editor-inspector-panel" aria-selected={tab===key} onClick={() => setTab(String(key))}><Component size={15} /><span>{String(label)}</span></button>
      })}
    </div>
    <fieldset disabled={busy} className={styles.inspectorBody} role="tabpanel" id="editor-inspector-panel" aria-labelledby={`editor-tab-${tab}`}>
      <legend className="sr-only">ปรับค่าตัดต่อ</legend>
      {tab==='color'?<EditorColorPanel shot={shot} onChange={color=>onShot({color})} onApplyAll={color=>onUpdate({shots:input.shots.map(s=>({...s,color:{...color}}))})}/>:null}
      {tab==='clip' ? <>
        <div className={styles.sectionHeading}><h3>{music ? 'แทร็กเสียง' : 'คุณสมบัติคลิป'}</h3><span>{clip ? `#${selection.index+1}` : 'ยังไม่เลือก'}</span></div>
        {!clip ? <p className={styles.help}>เลือกคลิปบนไทม์ไลน์เพื่อปรับค่า</p> : <>
          <p className={styles.selectedName} title={clip.label}>{clip.label || clip.path}</p>
          <Range label="ความเร็ว" value={clip.speed ?? 1} min={.25} max={Math.min(4,Math.floor((clipEnd(clip,duration)-clipStart(clip))/.04*100)/100)} step={.05} suffix="×" onChange={speed => shot ? onShot({speed},true) : onMusic({speed})} />
          <Range label="เสียงคลิป" value={Math.round(clip.volume*100)} max={200} step={1} suffix="%" onChange={value => shot ? onShot({volume:value/100}) : onMusic({volume:value/100})} />
          <Button size="sm" variant={clip.muted?'secondary':'outline'} aria-pressed={clip.muted??false} onClick={()=>shot?onShot({muted:!clip.muted}):onMusic({muted:!clip.muted})}>{clip.muted?<VolumeX/>:<Volume2/>}{clip.muted?'เปิดเสียงที่เลือก':'ปิดเสียงที่เลือก'}</Button>
          <Range label={shot?'เฟดเข้า (ภาพและเสียง)':'เฟดเสียงเข้า'} value={clip.fade_in ?? 0} max={Math.min(30,clipDuration(clip,duration))} step={.1} suffix="s" onChange={fade_in => shot ? onShot({fade_in}) : onMusic({fade_in})} />
          <Range label={shot?'เฟดออก (ภาพและเสียง)':'เฟดเสียงออก'} value={clip.fade_out ?? 0} max={Math.min(30,clipDuration(clip,duration))} step={.1} suffix="s" onChange={fade_out => shot ? onShot({fade_out}) : onMusic({fade_out})} />
          <div className={styles.fieldPair}>
            <label>จุดเข้า In (วินาที)<TimeInput label="จุดเข้า In" min={0} max={Math.max(0,clipEnd(clip,duration)-.04*(clip.speed??1))} value={clipStart(clip)} onCommit={trim_start=>{if(shot)onShot({trim_start},true);else onMusic({trim_start})}} /></label>
            <label>จุดออก Out (วินาที)<TimeInput label="จุดออก Out" min={clipStart(clip)+.04*(clip.speed??1)} max={duration} value={clipEnd(clip,duration)} onCommit={trim_end=>{if(shot)onShot({trim_end},true);else onMusic({trim_end})}} /></label>
          </div>
          <p className={styles.help}>ต้นฉบับ {formatTime(duration)} · จุดเข้า–ออกอ้างอิงเวลาต้นฉบับ</p>
          {music ? <><label className={styles.field}>เริ่มบนไทม์ไลน์ (วินาที)<Input aria-label="เวลาเริ่มแทร็กเสียง" type="number" min={0} max={14400} step={.1} value={music.start} onChange={e=>onMusic({start:Math.max(0,Number(e.target.value))})} /></label><label className={styles.check}><input type="checkbox" checked={music.loop} onChange={e=>onMusic({loop:e.target.checked})} />วนซ้ำจนจบวิดีโอ</label></> : null}
          {shot ? <>
            <div className={styles.divider} />
            <div className={styles.sectionHeading}><h3><Crop size={15} />ครอป / จัดกรอบ</h3></div>
            <div className={styles.ratioButtons}>{[['16:9',16/9],['9:16',9/16],['1:1',1]].map(([name,value])=><Button size="sm" variant="outline" key={name} onClick={()=>cropPreset(Number(value))}>{name}</Button>)}</div>
            <Range label="ครอป ซ้าย" value={crop.x*100} max={(1-crop.width)*100} step={.1} suffix="%" onChange={x=>onShot({crop:{...crop,x:x/100}})} />
            <Range label="ครอป บน" value={crop.y*100} max={(1-crop.height)*100} step={.1} suffix="%" onChange={y=>onShot({crop:{...crop,y:y/100}})} />
            <Range label="ครอป กว้าง" value={crop.width*100} min={5} max={100} step={.1} suffix="%" onChange={width=>onShot({crop:{...crop,width:width/100,x:Math.min(crop.x,1-width/100)}})} />
            <Range label="ครอป สูง" value={crop.height*100} min={5} max={100} step={.1} suffix="%" onChange={height=>onShot({crop:{...crop,height:height/100,y:Math.min(crop.y,1-height/100)}})} />
            <div className={styles.fieldPair}><Button size="sm" variant="outline" onClick={()=>onShot({crop:fullCrop})}><RotateCcw />รีเซ็ตครอป</Button><Button size="sm" variant={cropEditing?'secondary':'outline'} aria-pressed={cropEditing} onClick={()=>onCropEditing(!cropEditing)}><Crop />ลากบนภาพ</Button></div>
            <div className={styles.divider} />
            <h3>ลบช่วงภายในคลิป</h3>
            <p className={styles.help}>ระบุเวลาต้นฉบับ ระบบจะเก็บส่วนก่อนและหลังช่วงที่ลบ</p>
            <div className={styles.fieldPair}><label>เริ่มลบ<Input type="number" aria-label="เริ่มช่วงที่ลบ" min={clipStart(clip)} max={clipEnd(clip,duration)} step={.1} value={range.from} onChange={e=>setRange({...range,from:Number(e.target.value)})} /></label><label>สิ้นสุด<Input type="number" aria-label="จบช่วงที่ลบ" min={clipStart(clip)} max={clipEnd(clip,duration)} step={.1} value={range.to} onChange={e=>setRange({...range,to:Number(e.target.value)})} /></label></div>
            <Button size="sm" variant="destructive" disabled={range.from<clipStart(clip)||range.to>clipEnd(clip,duration)||range.from>=range.to} onClick={()=>onRemoveRange(range.from,range.to)}>ลบช่วงที่ระบุ</Button>
          </> : null}
        </>}
      </> : null}
      {tab==='sound' ? <>
        <h3>มิกซ์เสียง</h3>
        {input.shots.map((shot,i)=><div key={i} className={styles.audioItem}><span>{i+1}. {shot.label||'คลิปหลัก'}</span><Button size="icon-xs" variant={shot.muted?'secondary':'ghost'} aria-label={`${shot.muted?'เปิด':'ปิด'}เสียงคลิป ${i+1}`} aria-pressed={shot.muted??false} onClick={()=>onUpdate({shots:input.shots.map((s,index)=>index===i?{...s,muted:!s.muted}:s)})}>{shot.muted?<VolumeX/>:<Volume2/>}</Button></div>)}
        <Range label="เสียงรวม" value={input.master_volume*100} max={200} step={1} suffix="%" onChange={value=>onUpdate({master_volume:value/100})} />
        <label className={styles.check}><input type="checkbox" checked={input.normalize_audio} onChange={e=>onUpdate({normalize_audio:e.target.checked})} />ปรับความดังมาตรฐาน −16 LUFS</label>
        <p className={styles.help}>ความดังเกิน 100% และการปรับมาตรฐานมีผลเต็มรูปแบบในไฟล์ส่งออก พรีวิวจำกัดเสียงไว้ที่ 100%</p>
        <div className={styles.divider} /><h3>เพลงประกอบ / เสียงแยก</h3>
        <label className={styles.upload}><Upload size={17} /><span>เพิ่มไฟล์เพลงหรือเสียง</span><input type="file" accept="audio/*,video/mp4,video/webm" aria-label="อัปโหลดเพลงประกอบ" disabled={(input.music?.length ?? 0)>=10} onChange={e=>{const f=e.target.files?.[0];e.target.value='';if(f)onUploadMusic(f)}} /></label>
        <p className={styles.help}>MP3, WAV, M4A, AAC, OGG, FLAC หรือวิดีโอ · สูงสุด 100 MB / ไฟล์ และ 10 แทร็ก</p>
        {(input.music ?? []).map((track,i)=><div className={styles.audioItem} key={i}><Music2 size={15}/><span>{track.label || `เสียง ${i+1}`}</span><Button size="icon-xs" variant={track.muted?'secondary':'ghost'} aria-label={`${track.muted?'เปิด':'ปิด'}เสียงแทร็ก ${i+1}`} aria-pressed={track.muted??false} onClick={()=>onUpdate({music:input.music!.map((m,index)=>index===i?{...m,muted:!m.muted}:m)})}>{track.muted?<VolumeX/>:<Volume2/>}</Button><Button size="icon-xs" variant="ghost" aria-label={`นำเสียง ${i+1} ออก`} onClick={()=>onUpdate({music:input.music!.filter((_,index)=>index!==i)})}><X /></Button></div>)}
        <p className={styles.help}>เลือกแทร็กสีชมพูบนไทม์ไลน์ แล้วเปิดแท็บคลิปเพื่อปรับระดับเสียง จุดตัด และเฟด</p>
      </> : null}
      {tab==='subtitles' ? <>
        <h3>ซับไตเติลอัตโนมัติ</h3>
        <label className={styles.field}>ภาษาที่พูด<select aria-label="ภาษาซับ" value={input.language} onChange={e=>onUpdate({language:e.target.value as 'th'|'auto'},true)}><option value="th">ภาษาไทย</option><option value="auto">ตรวจภาษาอัตโนมัติ</option></select></label>
        <Button variant="secondary" disabled={!input.shots.length||!caps?.transcribe_ready||active} onClick={()=>onSubmit('transcribe')}><Captions />สร้างซับจากเสียง</Button>
        <p className={styles.help}>ตัด/เรียงคลิปแล้วระบบจะปรับเวลาซับเมื่อจับคู่ได้ และเก็บซับสำรองไว้ หากจับคู่ไม่ได้จะเก็บข้อความเดิมและให้สร้างซับใหม่ก่อนฝังลงวิดีโอ</p>
        {input.subtitles.length&&!input.subtitle_key?<p role="alert" className={styles.help}>ซับเดิมอาจไม่ตรงกับไทม์ไลน์ปัจจุบัน เก็บข้อความไว้แล้ว กรุณาสร้างซับใหม่ก่อนฝังหรือส่งออก SRT ปัจจุบัน</p>:null}
        {input.subtitle_backup?<Button size="sm" variant="outline" onClick={()=>{const url=URL.createObjectURL(new Blob([subtitleSrt(input.subtitle_backup!.subtitles)],{type:'application/x-subrip;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download='subtitles-backup.srt';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}}>ดาวน์โหลดซับสำรอง SRT</Button>:null}
        <label className={styles.check}><input type="checkbox" checked={input.burn_subtitles} disabled={!input.subtitle_key||!caps?.burn_ready} onChange={e=>onUpdate({burn_subtitles:e.target.checked})} />ฝังซับลงในวิดีโอ</label>
        {id && input.subtitle_key && !dirty ? <a href={editorSrtUrl(id)} className={styles.download}>ดาวน์โหลด SRT</a> : null}
        {!input.subtitles.length ? <p className={styles.help}>ยังไม่มีข้อความซับ</p> : input.subtitles.map((s,i)=><label className={styles.field} key={i}><span className={styles.help}>{formatTime(s.start)} → {formatTime(s.end)}</span><Textarea aria-label={`ข้อความซับ ${i+1}`} maxLength={2000} value={s.text} onChange={e=>onUpdate({subtitles:input.subtitles.map((item,index)=>index===i?{...item,text:e.target.value}:item)})}/></label>)}
      </> : null}
      {tab==='settings' ? <>
        <h3>ตั้งค่าวิดีโอ</h3>
        <label className={styles.field}>ชุดตั้งค่าส่งออก<select aria-label="ชุดตั้งค่าส่งออก" value="" onChange={e=>{const preset=EXPORT_PRESETS.find(p=>p.id===e.target.value);if(preset)onUpdate({aspect_ratio:preset.aspect_ratio,output_resolution:preset.output_resolution,fps:preset.fps},true)}}><option value="" disabled>เลือกชุดตั้งค่า…</option>{EXPORT_PRESETS.map(p=><option key={p.id} value={p.id}>{p.label}</option>)}</select></label>
        <label className={styles.field}>ชื่อผลงาน<Input aria-label="ชื่อ EP" value={input.title} maxLength={200} onChange={e=>onUpdate({title:e.target.value})}/></label>
        <label className={styles.field}>บันทึกในโปรเจกต์<select aria-label="โปรเจกต์ของ EP" value={input.project_id || ''} onChange={e=>onUpdate({project_id:e.target.value||null})}><option value="">ไม่ระบุโปรเจกต์</option>{projects.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        <label className={styles.field}>อัตราส่วนภาพส่งออก<select aria-label="อัตราส่วนภาพส่งออก" value={input.aspect_ratio ?? 'original'} onChange={e=>onUpdate({aspect_ratio:e.target.value as EditorInput['aspect_ratio']})}><option value="original">ตามคลิปแรก</option><option value="16:9">16:9 · แนวนอน</option><option value="9:16">9:16 · แนวตั้ง</option><option value="1:1">1:1 · จัตุรัส</option></select></label>
        <label className={styles.field}>ความละเอียดส่งออก<select aria-label="ความละเอียดส่งออก" value={input.output_resolution??'original'} onChange={e=>onUpdate({output_resolution:e.target.value as EditorInput['output_resolution']})}><option value="original">ตามคลิปต้นฉบับ</option><option value="720p">720p · ด้านยาว 1280 / จัตุรัส 720</option><option value="1080p">1080p · ด้านยาว 1920 / จัตุรัส 1080</option></select></label>
        <p className={styles.help}>H.264 / AAC · อัตราเฟรมเลือกจากแถบด้านบน · เก็บสัดส่วนภาพโดยเติมขอบดำ</p>
        <div className={styles.divider}/><h3>ภาพปิดท้าย (End Card)</h3>
        <label className={styles.upload}><Upload size={17}/><span>อัปโหลดภาพปิดท้าย</span><input aria-label="อัปโหลด End Card" type="file" accept="image/png,image/jpeg,image/webp" onChange={e=>{const f=e.target.files?.[0];e.target.value='';if(f)onUploadCard(f)}}/></label>
        {input.end_card ? <>
          {/* eslint-disable-next-line @next/next/no-img-element -- local uploaded image */}
          <img src={editorCardUrl(input.end_card.image)} alt="ตัวอย่าง End Card" className={styles.endCardImage}/>
          <label className={styles.field}>ระยะเวลา (วินาที)<Input type="number" aria-label="เวลา End Card" min={1} max={30} value={input.end_card.duration} onChange={e=>onUpdate({end_card:{...input.end_card!,duration:Math.max(1,Math.min(30,Number(e.target.value)))}})}/></label>
          <Button size="sm" variant="outline" onClick={()=>onUpdate({end_card:null})}>นำภาพปิดท้ายออก</Button>
        </> : <p className={styles.help}>PNG / JPEG / WebP ไม่เกิน 10 MB</p>}
        <div className={styles.divider}/><h3>สถานะระบบ</h3><p className={styles.help}>{caps?.render_ready ? '● FFmpeg พร้อมส่งออก' : 'FFmpeg ยังไม่พร้อม'}<br/>{caps?.transcribe_ready?'● Whisper พร้อมสร้างซับ':'Whisper ยังไม่พร้อม'}</p>{caps?.issues.map(issue=><p key={issue} className={styles.help}>{issue}</p>)}
      </> : null}
    </fieldset>
  </aside>
}
