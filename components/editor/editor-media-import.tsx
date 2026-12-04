'use client'

import { useState } from 'react'
import { Upload } from 'lucide-react'
import { toast } from 'sonner'
import { importEditorMedia, type EditorImportedMedia } from '@/lib/editor'
import styles from './editor-workspace.module.css'

export function EditorMediaImport({disabled,onPerform,onImported}:{disabled:boolean;onPerform:(fn:()=>Promise<void>)=>void;onImported:(media:EditorImportedMedia[])=>void}){
  const [imageSeconds,setImageSeconds]=useState(5)
  const [progress,setProgress]=useState('')
  return <div className={styles.importTools}>
    <label className={styles.upload}><Upload size={15}/><span>นำเข้าวิดีโอ / รูป</span><input type="file" aria-label="นำเข้าวิดีโอหรือรูปภาพ" multiple disabled={disabled} accept=".mp4,.mov,.mkv,.webm,.avi,.png,.jpg,.jpeg,.webp" onChange={event=>{
      const files=Array.from(event.target.files??[]);event.target.value=''
      if(!files.length)return
      if(files.length>20){toast.error('เลือกได้สูงสุด 20 ไฟล์ต่อครั้ง');return}
      onPerform(async()=>{
        const imported:EditorImportedMedia[]=[],failures:string[]=[]
        try{
          for(const [index,file] of files.entries()){
            setProgress(`${index+1}/${files.length} · ${file.name}`)
            try{
              const max=/\.(png|jpe?g|webp)$/i.test(file.name)?10:500
              if(file.size>max*1024*1024)throw new Error(`ไฟล์ใหญ่เกิน ${max} MB`)
              imported.push(await importEditorMedia(file,imageSeconds))
            }catch(error){failures.push(`${file.name}: ${error instanceof Error?error.message:'นำเข้าไม่สำเร็จ'}`)}
          }
          if(imported.length){onImported(imported);toast.success(`นำเข้าสำเร็จ ${imported.length} ไฟล์ เลือกไว้แล้ว กดเพิ่มที่เลือกเพื่อวางบนไทม์ไลน์`)}
          if(failures.length)throw new Error(`นำเข้าไม่สำเร็จ ${failures.length} ไฟล์:\n${failures.join('\n')}`)
        }finally{setProgress('')}
      })
    }}/></label>
    <label className={styles.help}>ความยาวรูป <select aria-label="ความยาวรูปที่นำเข้า" disabled={disabled} value={imageSeconds} onChange={e=>setImageSeconds(Number(e.target.value))}>{[3,5,8,10,15,30].map(seconds=><option key={seconds} value={seconds}>{seconds} วินาที</option>)}</select></label>
    <p className={styles.help}>นำเข้าเป็น MP4 30fps ด้านยาวไม่เกิน 1920px</p>
    {progress?<p role="status" className={styles.help}>กำลังนำเข้า {progress}</p>:null}
  </div>
}
