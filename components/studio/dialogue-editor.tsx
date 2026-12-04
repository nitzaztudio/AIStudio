'use client'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'

type Line = { speaker: string; text: string }

export function DialogueEditor({ value, onChange }: { value: Line[]; onChange: (lines: Line[]) => void }) {
  return <div className="space-y-2">
    <p className="text-sm font-medium">บทพูด</p>
    <p className="text-xs text-muted-foreground">พูดเฉพาะข้อความที่ระบุด้านล่าง หากเว้นว่างจะไม่มีบทพูด ข้อความใน Prompt ใช้กำกับภาพเท่านั้น</p>
    {value.map((line, index) => <div key={index} className="space-y-2 rounded-md border border-border p-2">
      <Input aria-label={`ผู้พูด ${index + 1}`} placeholder="ผู้พูด" value={line.speaker} maxLength={80} onChange={event => onChange(value.map((item, i) => i === index ? { ...item, speaker: event.target.value } : item))} />
      <Textarea aria-label={`บทพูด ${index + 1}`} placeholder="ข้อความที่ต้องการให้พูด" value={line.text} maxLength={500} onChange={event => onChange(value.map((item, i) => i === index ? { ...item, text: event.target.value } : item))} />
      <Button type="button" variant="ghost" size="sm" onClick={() => onChange(value.filter((_, i) => i !== index))}>ลบบทพูด {index + 1}</Button>
    </div>)}
    <Button type="button" variant="outline" size="sm" disabled={value.length >= 8} onClick={() => onChange([...value, { speaker: '', text: '' }])}>เพิ่มบทพูด</Button>
  </div>
}
