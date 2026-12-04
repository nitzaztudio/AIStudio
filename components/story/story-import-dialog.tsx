'use client'

import { useRef, useState } from 'react'
import { Clipboard, FileUp, LoaderCircle, Upload } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Textarea } from '@/components/ui/textarea'
import { ProjectPicker } from '@/components/characters/character-picker'
import { MAX_STORY_IMPORT_BYTES, previewStoryImport, storyImportTemplate, submitStoryImport, type StoryImportPreview } from '@/lib/story-import'
import type { StoryPlan } from '@/lib/story'

export function StoryImportDialog({ disabled, projectId, canImport, onImported }: {
  disabled: boolean; projectId: string | null; canImport: () => boolean
  onImported: (plan: StoryPlan) => void
}) {
  const [open, setOpen] = useState(false)
  const [content, setContent] = useState('')
  const [project, setProject] = useState<string | null>(null)
  const [preview, setPreview] = useState<StoryImportPreview | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const pending = useRef(false)
  const version = useRef(0)
  const input = useRef<HTMLInputElement>(null)
  const change = (value: string) => { version.current++; setContent(value); setPreview(null); setError('') }
  async function run(action: () => Promise<void>) {
    if (pending.current) return
    pending.current = true; setBusy(true); setError('')
    try { await action() } catch (err) { setError(err instanceof Error ? err.message : 'นำเข้าไม่สำเร็จ') }
    finally { pending.current = false; setBusy(false) }
  }
  async function validate() {
    const requestVersion = version.current
    if (new TextEncoder().encode(content).length > MAX_STORY_IMPORT_BYTES) throw new Error('ข้อมูลใหญ่เกิน 2 MB')
    const result = await previewStoryImport(content, project)
    if (requestVersion === version.current) setPreview(result)
  }
  async function save() {
    if (!preview || !canImport()) return
    const result = await submitStoryImport(content, project)
    onImported(result); setOpen(false); change('')
    toast.success('นำเข้าเป็นร่างใหม่แล้ว ตรวจช็อตก่อนสั่งผลิต')
  }
  return <>
    <Button variant="outline" disabled={disabled} onClick={() => { setProject(projectId); setPreview(null); setError(''); setOpen(true) }}><Upload />นำเข้าจาก ChatGPT / Claude</Button>
    <Dialog open={open} onOpenChange={value => { if (!pending.current) setOpen(value) }}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-2xl">
        <DialogHeader><DialogTitle>นำเข้าบทและพรอมป์ต์จาก AI</DialogTitle><DialogDescription>วางข้อความหรือ JSON จาก ChatGPT / Claude หรือเลือกไฟล์ JSON ขนาดไม่เกิน 2 MB</DialogDescription></DialogHeader>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" disabled={busy} onClick={() => void run(async () => { const template = await storyImportTemplate(); await navigator.clipboard.writeText(template.instructions); toast.success('คัดลอกแม่แบบแล้ว วางใน ChatGPT หรือ Claude พร้อมโจทย์ของคุณ') })}><Clipboard />คัดลอกแม่แบบให้ AI</Button>
          <Button variant="outline" disabled={busy} onClick={() => input.current?.click()}><FileUp />เลือกไฟล์ JSON</Button>
          <input ref={input} type="file" accept=".json,application/json" className="sr-only" aria-label="เลือกไฟล์ JSON สำหรับ Story" disabled={busy} onChange={event => {
            const file = event.target.files?.[0]; event.target.value = ''
            if (!file) return
            void run(async () => { if (file.size > MAX_STORY_IMPORT_BYTES) throw new Error('ไฟล์ใหญ่เกิน 2 MB'); change(await file.text()) })
          }} />
        </div>
        <label className="flex flex-col gap-2 text-sm">ข้อความหรือ JSON จาก AI
          <Textarea value={content} disabled={busy} rows={10} className="max-h-72 resize-y font-mono text-xs" placeholder="วางโจทย์เรื่อง หรือ JSON ที่มี chapters > scenes > shots" onChange={event => change(event.target.value)} />
        </label>
        <fieldset disabled={busy} className="min-w-0"><legend className="sr-only">โปรเจกต์สำหรับเรื่องที่นำเข้า</legend><ProjectPicker value={project || ''} onChange={value => { version.current++; setProject(value || null); setPreview(null); setError('') }} /></fieldset>
        <p className="text-xs text-muted-foreground">ข้อความธรรมดาจะเป็นโจทย์เรื่อง ส่วน JSON จะแยกตอน ฉาก และช็อตให้ สร้างเป็นร่างใหม่โดยยังไม่สั่งผลิตวิดีโอ</p>
        {error ? <p role="alert" className="break-words text-sm text-destructive">{error}</p> : null}
        {preview ? <section aria-label="ตัวอย่างก่อนนำเข้า" className="flex flex-col gap-2 rounded-lg border p-3 text-sm">
          <p className="font-medium">{preview.plan.title || 'เรื่องไม่มีชื่อ'}</p>
          <p>{preview.counts.chapters} ตอน · {preview.counts.scenes} ฉาก · {preview.counts.shots} ช็อต</p>
          <p className="line-clamp-4 whitespace-pre-wrap text-muted-foreground">{preview.plan.premise || preview.plan.synopsis}</p>
          {preview.plan.chapters[0]?.scenes[0]?.shots[0] ? <p className="line-clamp-3 break-words text-xs">พรอมป์ต์ช็อตแรก: {preview.plan.chapters[0].scenes[0].shots[0].prompt}</p> : null}
          {preview.warnings.map(warning => <p key={warning} className="text-muted-foreground">{warning}</p>)}
        </section> : null}
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="outline" disabled={busy} onClick={() => setOpen(false)}>ยกเลิก</Button>
          <Button variant="secondary" disabled={busy || !content.trim()} onClick={() => void run(validate)}>{busy ? <LoaderCircle className="animate-spin" /> : null}ตรวจและดูตัวอย่าง</Button>
          <Button disabled={busy || !preview} onClick={() => void run(save)}>บันทึกเป็นร่างใหม่</Button>
        </div>
      </DialogContent>
    </Dialog>
  </>
}
