'use client'

import { RotateCcw, Layers } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { colorPresets, neutralColor } from '@/lib/editor-color'
import type { EditorColorGrade, EditorShot } from '@/lib/editor'
import styles from './editor-workspace.module.css'

const controls: {key:keyof EditorColorGrade;label:string;min:number;max:number}[] = [
  {key:'brightness',label:'ความสว่าง',min:-100,max:100},
  {key:'contrast',label:'คอนทราสต์',min:0,max:200},
  {key:'saturation',label:'ความอิ่มสี',min:0,max:200},
  {key:'temperature',label:'อุณหภูมิสี',min:-100,max:100},
]

export function EditorColorPanel({shot,onChange,onApplyAll}:{
  shot?:EditorShot
  onChange:(color:EditorColorGrade)=>void
  onApplyAll:(color:EditorColorGrade)=>void
}) {
  if(!shot)return <p className={styles.help}>เลือกคลิปวิดีโอบนไทม์ไลน์เพื่อปรับโทนสี</p>
  const color={...neutralColor,...shot.color}
  const preset=colorPresets.find(p=>controls.every(({key})=>p.color[key]===color[key]))
  return <div className={styles.colorPanel}>
    <div className={styles.sectionHeading}><h3>ย้อมโทนสีวิดีโอ</h3></div>
    <p className={styles.selectedName} title={shot.label}>{shot.label||shot.path}</p>
    <label className={styles.field}>พรีเซ็ตโทนสี
      <select aria-label="พรีเซ็ตโทนสี" value={preset?.id??'custom'} onChange={e=>{
        const selected=colorPresets.find(p=>p.id===e.target.value)
        if(selected)onChange({...selected.color})
      }}>
        {!preset?<option value="custom">ปรับเอง</option>:null}
        {colorPresets.map(p=><option key={p.id} value={p.id}>{p.label}</option>)}
      </select>
    </label>
    <div className={styles.divider}/>
    {controls.map(({key,label,min,max})=><label key={key} className={styles.range}>
      <span>{label}<output>{color[key]}{key==='contrast'||key==='saturation'?'%':''}</output></span>
      <input type="range" aria-label={label} min={min} max={max} step={1} value={color[key]} onChange={e=>onChange({...color,[key]:Number(e.target.value)})}/>
    </label>)}
    <p className={styles.help}>อุณหภูมิสี: ค่าลบให้โทนเย็น ค่าบวกให้โทนอุ่น<br/>ปรับแล้วเห็นผลในพรีวิว และใช้กับไฟล์ส่งออกด้วย</p>
    <div className={styles.divider}/>
    <Button size="sm" variant="outline" onClick={()=>onChange({...neutralColor})}><RotateCcw/>คืนค่าสีต้นฉบับ</Button>
    <Button size="sm" variant="secondary" onClick={()=>onApplyAll({...color})}><Layers/>ใช้โทนนี้กับทุกคลิป</Button>
    <p className={styles.help}>บันทึกสีแยกแต่ละคลิป ใช้ Undo/Redo ย้อนกลับได้ การปรับสีไม่ล้างซับ</p>
  </div>
}
