'use client'

import { ArrowDown, ArrowUp, Copy, Eye, EyeOff, Trash2, Type, Layers } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import type { EditorLayer, EditorCapabilities } from '@/lib/editor'
import { positionLayer } from '@/lib/editor-layers'
import styles from './editor-workspace.module.css'

function NumberField({label,value,min=0,max=14400,step=.1,onChange}: {label:string;value:number;min?:number;max?:number;step?:number;onChange:(n:number)=>void}) {
  return <label className={styles.field}>{label}<Input key={value} type="number" aria-label={label} defaultValue={Number(value.toFixed(4))} min={min} max={max} step={step}
    onBlur={e=>{const n=Number(e.target.value);if(Number.isFinite(n))onChange(Math.max(min,Math.min(max,n)))}}
    onKeyDown={e=>{if(e.key==='Enter')e.currentTarget.blur()}}/></label>
}

export function EditorLayerPanel({layer,index,count,total,duration,busy,caps,onChange,onBack,onDelete,onDuplicate,onOrder}: {
  layer:EditorLayer;index:number;count:number;total:number;duration:number;busy:boolean;caps:EditorCapabilities|null
  onChange:(layer:EditorLayer)=>void;onBack:()=>void;onDelete:()=>void;onDuplicate:()=>void;onOrder:(offset:number)=>void
}) {
  function patch(changes:Partial<EditorLayer>) {onChange({...layer,...changes} as EditorLayer)}
  return <aside className={styles.inspector} aria-label="แก้ไขเลเยอร์"><div className={styles.layerPanelHeading}>
    <h3>{layer.kind==='video'?<Layers size={17}/>:<Type size={17}/>} เลเยอร์ {index+1}</h3><Button size="xs" variant="ghost" onClick={onBack}>เครื่องมือหลัก</Button></div>
    <fieldset disabled={busy} className={styles.layerFields}>
      <label className={styles.field}>ชื่อเลเยอร์<Input aria-label="ชื่อเลเยอร์" value={layer.label} maxLength={300} onChange={e=>patch({label:e.target.value})}/></label>
      <div className={styles.layerButtonRow}><Button size="sm" variant="outline" onClick={()=>patch({enabled:!layer.enabled})}>{layer.enabled?<Eye/>:<EyeOff/>}{layer.enabled?'ซ่อนเลเยอร์':'แสดงเลเยอร์'}</Button><Button size="icon-sm" variant="outline" aria-label="ทำสำเนาเลเยอร์" disabled={count>=32} onClick={onDuplicate}><Copy/></Button><Button size="icon-sm" variant="destructive" aria-label="ลบเลเยอร์" onClick={onDelete}><Trash2/></Button></div>
      <div className={styles.layerButtonRow}><Button size="sm" variant="outline" disabled={index>=count-1} onClick={()=>onOrder(1)}><ArrowUp/>ขึ้นชั้นบน</Button><Button size="sm" variant="outline" disabled={index<=0} onClick={()=>onOrder(-1)}><ArrowDown/>ลงชั้นล่าง</Button></div>
      <p className={styles.help}>เลขเลเยอร์มากกว่าอยู่ด้านบน · ลากบนจอพรีวิวเพื่อย้ายตำแหน่ง</p>
      <NumberField label="เริ่มเลเยอร์ (วินาที)" value={layer.start} max={Math.max(0,layer.end-.04)} onChange={start=>patch({start})}/>
      <NumberField label="จบเลเยอร์ (วินาที)" value={layer.end} min={layer.start+.04} onChange={end=>patch({end})}/>
      {layer.end>total?<p className={styles.help}>ส่วนที่เกินความยาววิดีโอหลักจะไม่ถูกส่งออก</p>:null}
      <NumberField label="ตำแหน่ง X (%)" value={layer.x*100} max={layer.kind==='video'?(1-layer.width)*100:99} step={1} onChange={x=>onChange(positionLayer(layer,x/100,layer.y))}/>
      <NumberField label="ตำแหน่ง Y (%)" value={layer.y*100} max={layer.kind==='video'?(1-layer.height)*100:99} step={1} onChange={y=>onChange(positionLayer(layer,layer.x,y/100))}/>
      <NumberField label="ความทึบ (%)" value={layer.opacity*100} max={100} step={1} onChange={opacity=>patch({opacity:opacity/100})}/>
      {layer.kind==='video'?<>
        <NumberField label="ความกว้างเลเยอร์ (%)" value={layer.width*100} min={5} max={(1-layer.x)*100} step={1} onChange={width=>onChange({...layer,width:width/100})}/>
        <NumberField label="ความสูงเลเยอร์ (%)" value={layer.height*100} min={5} max={(1-layer.y)*100} step={1} onChange={height=>onChange({...layer,height:height/100})}/>
        <NumberField label="จุดเข้าไฟล์เลเยอร์ (วินาที)" value={layer.trim_start??0} max={Math.max(0,(layer.trim_end??duration)-.04*(layer.speed??1))} onChange={trim_start=>onChange({...layer,trim_start})}/>
        <NumberField label="จุดออกไฟล์เลเยอร์ (วินาที)" value={layer.trim_end??duration} min={(layer.trim_start??0)+.04*(layer.speed??1)} max={duration} onChange={trim_end=>onChange({...layer,trim_end})}/>
        <NumberField label="ความเร็วเลเยอร์" value={layer.speed??1} min={.25} max={Math.max(.25,Math.min(4,((layer.trim_end??duration)-(layer.trim_start??0))/.04))} step={.25} onChange={speed=>onChange({...layer,speed})}/>
        <NumberField label="เสียงเลเยอร์ (%)" value={layer.volume*100} max={200} step={1} onChange={volume=>onChange({...layer,volume:volume/100})}/>
        <label className={styles.check}><input type="checkbox" checked={layer.muted??false} onChange={e=>onChange({...layer,muted:e.target.checked})}/>ปิดเสียงเลเยอร์</label>
        <p className={styles.help}>คลิปซ้อนเริ่มแบบปิดเสียง เปิดเสียงได้ที่ช่องด้านบน และหยุดเมื่อคลิปต้นฉบับจบ ไม่มีการวนซ้ำ</p>
      </>:<>
        <label className={styles.field}>ข้อความ<Textarea aria-label="ข้อความเลเยอร์" rows={5} maxLength={2000} value={layer.text} onChange={e=>onChange({...layer,text:e.target.value})}/></label>
        <p className={styles.help}>กด Enter เพื่อขึ้นบรรทัดใหม่ ข้อความไม่ตัดบรรทัดอัตโนมัติและถูกตัดที่ขอบภาพ</p>
        <label className={styles.field}>ฟอนต์<select aria-label="ฟอนต์ข้อความ" value={layer.font} onChange={e=>onChange({...layer,font:e.target.value as 'thai'|'sans'})}><option value="thai">ฟอนต์ไทย · {caps?.layer_fonts?.find(f=>f.key==='thai')?.family??'ค่าเริ่มต้น'}</option><option value="sans">Sans · {caps?.layer_fonts?.find(f=>f.key==='sans')?.family??'Sans'}</option></select></label>
        <NumberField label="ขนาดข้อความ (% ความสูงภาพ)" value={layer.font_size*100} min={1.5} max={30} step={.5} onChange={font_size=>onChange({...layer,font_size:font_size/100})}/>
        <label className={styles.check}><input type="checkbox" checked={layer.bold} onChange={e=>onChange({...layer,bold:e.target.checked})}/>ตัวหนา</label>
        <label className={styles.field}>สีข้อความ<input type="color" aria-label="สีข้อความ" value={layer.color} onChange={e=>onChange({...layer,color:e.target.value})}/></label>
        <label className={styles.field}>สีเส้นขอบ<input type="color" aria-label="สีเส้นขอบข้อความ" value={layer.outline_color} onChange={e=>onChange({...layer,outline_color:e.target.value})}/></label>
        <NumberField label="เส้นขอบ (% ความสูงภาพ)" value={layer.outline_width*100} max={2} step={.1} onChange={outline_width=>onChange({...layer,outline_width:outline_width/100})}/>
        <label className={styles.field}>สีพื้นหลัง<input type="color" aria-label="สีพื้นหลังข้อความ" value={layer.background} onChange={e=>onChange({...layer,background:e.target.value})}/></label>
        <NumberField label="ความทึบพื้นหลัง (%)" value={layer.background_opacity*100} max={100} step={1} onChange={background_opacity=>onChange({...layer,background_opacity:background_opacity/100})}/>
        {!caps?.layers_ready?<p role="status" className={styles.help}>ต้องใช้ Backend รุ่นใหม่พร้อม FFmpeg libass และฟอนต์เพื่อ preview/export ข้อความ</p>:null}
      </>}
    </fieldset>
  </aside>
}
