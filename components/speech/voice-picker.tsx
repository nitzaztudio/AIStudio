'use client'

import { useRef, useState, type FormEvent } from 'react'
import { Loader2, Mic, Trash2, Upload } from 'lucide-react'
import { toast } from 'sonner'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { createSpeechVoice, deleteSpeechVoice, speechVoiceAudioUrl, type SpeechVoice, type VoiceGender } from '@/lib/speech'

export const voiceGenderLabels: Record<VoiceGender, string> = { male: 'เสียงชาย', female: 'เสียงหญิง', other: 'เสียงอื่น ๆ' }
const selectClass = 'h-9 w-full rounded-lg border border-input bg-background px-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50'
const message = (error: unknown) => error instanceof Error ? error.message : 'จัดการเสียงต้นแบบไม่สำเร็จ'

interface VoicePickerProps {
  voices: SpeechVoice[]
  selectedId: string
  cloningReady: boolean
  onSelect: (id: string) => void
  onSaved: (voice: SpeechVoice) => void
  onDeleted: (id: string) => void
}

export function VoicePicker({ voices, selectedId, cloningReady, onSelect, onSaved, onDeleted }: VoicePickerProps) {
  const [uploading, setUploading] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [confirmDelete, setConfirmDelete] = useState('')
  const [error, setError] = useState('')
  const busy = useRef(false)
  const selected = voices.find(voice => voice.id === selectedId)

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy.current) return
    const form = event.currentTarget
    const data = new FormData(form)
    const file = data.get('file')
    if (!(file instanceof File) || !file.size || file.size > 20 * 1024 * 1024) {
      setError('กรุณาเลือกไฟล์เสียงที่มีขนาดไม่เกิน 20 MB')
      return
    }
    busy.current = true
    setUploading(true)
    setError('')
    try {
      const voice = await createSpeechVoice(data)
      onSaved(voice)
      form.reset()
      toast.success('บันทึกและเลือกเสียงต้นแบบแล้ว')
    } catch (error) {
      setError(message(error))
    } finally {
      busy.current = false
      setUploading(false)
    }
  }

  async function remove(voice: SpeechVoice) {
    if (busy.current) return
    busy.current = true
    setDeleting(true)
    setError('')
    try {
      await deleteSpeechVoice(voice.id)
      onDeleted(voice.id)
      setConfirmDelete('')
      toast.success('ลบเสียงต้นแบบแล้ว ไฟล์เสียงที่สร้างไว้ยังอยู่')
    } catch (error) {
      setError(message(error))
    } finally {
      busy.current = false
      setDeleting(false)
    }
  }

  return (
    <div className="flex min-w-0 flex-col gap-3 rounded-lg border border-border bg-muted/20 p-4">
      <label htmlFor="speech-voice" className="flex items-center gap-2 text-sm font-medium"><Mic className="size-4" />เลือกเสียงพูด</label>
      <select id="speech-voice" value={selectedId} className={selectClass} onChange={event => { onSelect(event.target.value); setConfirmDelete('') }} disabled={uploading || deleting}>
        <option value="">ไม่ใช้เสียงต้นแบบ — ให้โมเดลเลือกเสียง</option>
        {selectedId && !selected && <option value={selectedId} disabled>เสียงที่เลือกไม่อยู่ในคลัง กรุณาเลือกใหม่</option>}
        {(['male', 'female', 'other'] as const).map(gender => (
          <optgroup key={gender} label={voiceGenderLabels[gender]}>
            {voices.filter(voice => voice.gender === gender).map(voice => <option key={voice.id} value={voice.id}>{voiceGenderLabels[gender]} · {voice.name}</option>)}
          </optgroup>
        ))}
      </select>
      {voices.length === 0 && <p className="text-xs text-muted-foreground">ยังไม่มีเสียงชายหรือหญิงในคลัง เพิ่มคลิปต้นแบบด้านล่างเพื่อเลือกน้ำเสียงที่ต้องการ</p>}
      {!cloningReady && selectedId && <p role="alert" className="text-xs text-destructive">ComfyUI ยังไม่พร้อมใช้เสียงต้นแบบ กรุณาตรวจการเชื่อมต่อและ node DotsTTSVoiceClone</p>}
      {selected && (
        <div className="flex min-w-0 flex-col gap-2">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <span className="break-words text-muted-foreground">{voiceGenderLabels[selected.gender]} · {selected.name} · {selected.duration.toFixed(1)} วินาที</span>
            <Button type="button" size="sm" variant="ghost" onClick={() => setConfirmDelete(selected.id)} disabled={uploading || deleting} aria-label={`ลบเสียงต้นแบบ ${selected.name}`}><Trash2 className="size-3" />ลบเสียงนี้</Button>
          </div>
          <audio key={selected.id} controls preload="none" className="w-full" src={speechVoiceAudioUrl(selected.id)} aria-label={`ฟังเสียงต้นแบบ ${selected.name}`} />
          <p className="whitespace-pre-wrap break-words text-xs text-muted-foreground">ข้อความในคลิป: {selected.reference_text}</p>
          {confirmDelete === selected.id && (
            <div className="flex flex-wrap items-center gap-2 rounded-lg border border-border p-3">
              <span className="text-xs">ลบเสียงต้นแบบนี้ออกจากคลัง?</span>
              <Button type="button" size="sm" variant="destructive" disabled={deleting} onClick={() => void remove(selected)}>{deleting ? <Loader2 className="size-3 animate-spin" /> : null}ยืนยันลบเสียง</Button>
              <Button type="button" size="sm" variant="outline" disabled={deleting} onClick={() => setConfirmDelete('')}>เก็บเสียงไว้</Button>
            </div>
          )}
        </div>
      )}
      <details className="rounded-lg border border-border bg-background p-3">
        <summary className="cursor-pointer text-sm font-medium">เพิ่มเสียงชาย / หญิงจากคลิปต้นแบบ</summary>
        <form onSubmit={upload} className="mt-4 flex flex-col gap-3">
          <p className="text-xs leading-relaxed text-muted-foreground">ใช้คลิปพูดชัดเจนคนเดียว ยาว 3–15 วินาที ไม่มีดนตรี และเป็นเสียงที่คุณมีสิทธิ์ใช้งาน น้ำเสียงอ้างอิงจากคลิป ส่วนหมวดชาย / หญิงใช้จัดกลุ่มในคลัง</p>
          <div className="flex flex-col gap-1.5">
            <label htmlFor="voice-name" className="text-xs font-medium">ชื่อเสียงต้นแบบ</label>
            <Input id="voice-name" name="name" placeholder="เช่น ผู้บรรยายหญิง เสียงอบอุ่น" maxLength={80} required disabled={uploading} />
          </div>
          <div className="flex flex-col gap-1.5">
            <label htmlFor="voice-gender" className="text-xs font-medium">หมวดเสียง</label>
            <select id="voice-gender" name="gender" className={selectClass} defaultValue="female" disabled={uploading}>
              <option value="female">เสียงหญิง</option><option value="male">เสียงชาย</option><option value="other">เสียงอื่น ๆ</option>
            </select>
          </div>
          <div className="flex flex-col gap-1.5">
            <label htmlFor="voice-file" className="text-xs font-medium">ไฟล์เสียงต้นแบบ</label>
            <Input id="voice-file" name="file" type="file" accept=".wav,.mp3,.flac,.ogg,.m4a" required disabled={uploading} />
            <p className="text-xs text-muted-foreground">WAV, MP3, FLAC, OGG หรือ M4A · ไม่เกิน 20 MB</p>
          </div>
          <div className="flex flex-col gap-1.5">
            <label htmlFor="voice-transcript" className="text-xs font-medium">ข้อความที่พูดในคลิปต้นแบบ</label>
            <Textarea id="voice-transcript" name="reference_text" rows={3} placeholder="พิมพ์คำพูดในคลิปให้ตรงตามที่ได้ยิน" maxLength={2000} required disabled={uploading} />
          </div>
          <Button type="submit" variant="outline" disabled={uploading || deleting}>
            {uploading ? <Loader2 className="size-4 animate-spin" /> : <Upload className="size-4" />}{uploading ? 'กำลังบันทึกเสียง…' : 'บันทึกและใช้เสียงนี้'}
          </Button>
        </form>
      </details>
      {error && <p role="alert" className="break-words text-sm text-destructive">{error}</p>}
    </div>
  )
}
