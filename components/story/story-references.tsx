'use client'

import { useId, useState } from 'react'
import { ImagePlus, Trash2 } from 'lucide-react'
import { BACKEND_URL } from '@/lib/backend'
import { Button } from '@/components/ui/button'

interface Props {
  scope: 'ตอน' | 'ฉาก'
  names: string[]
  inherited?: number
  disabled: boolean
  onUpload: (files: File[]) => void
  onRemove: (index: number) => void
}

function ReferencePreview({ name, index }: { name: string; index: number }) {
  const [failed, setFailed] = useState(false)
  return <div className="flex aspect-square items-center justify-center overflow-hidden rounded-md bg-muted">
    {failed ? <span className="p-2 text-center text-xs text-muted-foreground">ไม่พบภาพ กรุณาอัปโหลดใหม่</span> :
      // Input images live on the configured ComfyUI, served by the backend proxy.
      // eslint-disable-next-line @next/next/no-img-element
      <img src={`${BACKEND_URL}/api/uploads/reference-image?name=${encodeURIComponent(name)}`} alt={`ภาพอ้างอิง ${index + 1}`} className="size-full object-contain" loading="lazy" onError={() => setFailed(true)} />}
  </div>
}

export function StoryReferences({ scope, names, inherited = 0, disabled, onUpload, onRemove }: Props) {
  const inputId = useId()
  return <section aria-label={`ภาพอ้างอิงของ${scope}`} className="flex min-w-0 flex-col gap-3 rounded-lg border border-border p-3">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h4 className="text-sm font-medium">ภาพอ้างอิงของ{scope} ({names.length}/9)</h4>
      <label htmlFor={inputId} className="text-xs text-muted-foreground">เพิ่มได้สูงสุด 9 รูป</label>
    </div>
    <input id={inputId} type="file" multiple accept=".png,.jpg,.jpeg,.webp,.bmp" disabled={disabled || names.length >= 9}
      aria-label={`เพิ่มภาพอ้างอิงของ${scope}`} className="min-w-0 text-sm file:mr-3 file:rounded-md file:border file:border-border file:bg-muted file:px-3 file:py-1.5 disabled:opacity-50"
      onChange={event => { const files = Array.from(event.target.files ?? []); event.target.value = ''; if (files.length) onUpload(files) }} />
    <p className="flex items-start gap-2 text-xs leading-relaxed text-muted-foreground"><ImagePlus className="mt-0.5 size-4 shrink-0"/>
      {scope === 'ตอน' ? 'ใช้กับทุกช็อตในตอนที่ฉากยังไม่มีภาพอ้างอิงของตัวเอง' : names.length ? 'ช็อตในฉากนี้ใช้ภาพชุดนี้แทนภาพของตอน' : inherited ? `กำลังใช้ภาพจากตอน ${inherited} รูป หากเพิ่มภาพจะใช้ภาพของฉากแทน` : 'ยังไม่มีภาพของฉากหรือตอน จะใช้ภาพตัวละครที่เลือก หรือสร้างจากข้อความ'}
    </p>
    {names.length > 0 ? <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-4">{names.map((name, index) =>
      <div key={name} className="flex min-w-0 flex-col gap-2 rounded-lg border border-border p-2">
        <ReferencePreview name={name} index={index}/>
        <span className="truncate text-xs text-muted-foreground" title={name}>{index + 1}. {name.split('/').pop()}</span>
        <Button type="button" variant="outline" size="sm" disabled={disabled} aria-label={`ลบภาพอ้างอิงของ${scope}รูปที่ ${index + 1}`} onClick={() => onRemove(index)}><Trash2/>ลบภาพ</Button>
      </div>)}</div> : null}
    <p className="text-xs text-muted-foreground">PNG, JPEG, WebP, BMP · ภาพชุดที่ใช้รวมกับภาพตัวละครต้องไม่เกิน 9 รูป · เปลี่ยนภาพแล้วต้องตรวจยืนยันช็อตใหม่</p>
  </section>
}
