'use client'

import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { AudioLines, CheckCircle2, Download, Loader2, RefreshCw, Volume2 } from 'lucide-react'
import { toast } from 'sonner'

import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { cn } from '@/lib/utils'
import { VoicePicker, voiceGenderLabels } from '@/components/speech/voice-picker'
import { createSpeech, fetchSpeechJobs, fetchSpeechStatus, fetchSpeechVoices, speechAudioUrl, type SpeechJob, type SpeechStatus, type SpeechVoice } from '@/lib/speech'

const MAX_TEXT = 1000
const labels: Record<SpeechJob['status'], string> = {
  SUBMITTING: 'กำลังส่งงาน', PENDING: 'รอในคิว', RUNNING: 'กำลังสร้างเสียง', DONE: 'พร้อมฟัง', FAILED: 'ไม่สำเร็จ',
}
const isActive = (job: SpeechJob) => !['DONE', 'FAILED'].includes(job.status)
const errorText = (error: unknown) => error instanceof Error ? error.message : 'เชื่อมต่อบริการเสียงไม่สำเร็จ'

export function SpeechStudio() {
  const [voices, setVoices] = useState<SpeechVoice[]>([])
  const [voiceId, setVoiceId] = useState('')
  const [text, setText] = useState('')
  const [model, setModel] = useState('')
  const [seed, setSeed] = useState('-1')
  const [format, setFormat] = useState<'mp3' | 'flac'>('mp3')
  const [status, setStatus] = useState<SpeechStatus | null>(null)
  const [jobs, setJobs] = useState<SpeechJob[]>([])
  const [checking, setChecking] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [connectionError, setConnectionError] = useState('')
  const [formError, setFormError] = useState('')
  const mounted = useRef(false)
  const submittingRef = useRef(false)
  const pollingRef = useRef(false)
  const voicesVersion = useRef(0)

  const refresh = useCallback(async (checkStatus = false) => {
    if (pollingRef.current) return
    pollingRef.current = true
    const voiceVersion = voicesVersion.current
    try {
      const [jobsResult, statusResult, voicesResult] = await Promise.allSettled([
        fetchSpeechJobs(), checkStatus ? fetchSpeechStatus() : Promise.resolve(null),
        checkStatus ? fetchSpeechVoices() : Promise.resolve(null),
      ])
      if (!mounted.current) return
      const errors: string[] = []
      if (jobsResult.status === 'fulfilled') setJobs(jobsResult.value)
      else errors.push(errorText(jobsResult.reason))
      if (statusResult.status === 'fulfilled' && statusResult.value) {
        const next = statusResult.value
        setStatus(next)
        setModel(current => next.models.includes(current) ? current : (next.default_model ?? ''))
      } else if (statusResult.status === 'rejected') errors.push(errorText(statusResult.reason))
      if (voicesResult.status === 'fulfilled' && voicesResult.value && voiceVersion === voicesVersion.current) setVoices(voicesResult.value)
      else if (voicesResult.status === 'rejected') errors.push(errorText(voicesResult.reason))
      setConnectionError(errors.join(' · '))
    } finally {
      pollingRef.current = false
      if (mounted.current) setChecking(false)
    }
  }, [])

  useEffect(() => {
    mounted.current = true
    void refresh(true)
    const timer = window.setInterval(() => void refresh(true), 15000)
    return () => { mounted.current = false; window.clearInterval(timer) }
  }, [refresh])

  const activeCount = jobs.filter(isActive).length
  useEffect(() => {
    if (!activeCount) return
    const timer = window.setInterval(() => void refresh(), 4000)
    return () => window.clearInterval(timer)
  }, [activeCount, refresh])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submittingRef.current) return
    const seedNumber = Number(seed)
    if (!text.trim() || Array.from(text.trim()).length > MAX_TEXT) {
      setFormError(`กรุณาใส่ข้อความ 1–${MAX_TEXT.toLocaleString()} ตัวอักษร`)
      return
    }
    if (!seed.trim() || !Number.isInteger(seedNumber) || seedNumber < -1 || seedNumber > 2147483647) {
      setFormError('Seed ต้องเป็นจำนวนเต็มระหว่าง -1 ถึง 2147483647')
      return
    }
    submittingRef.current = true
    setSubmitting(true)
    setFormError('')
    try {
      const job = await createSpeech({ text: text.trim(), model, seed: seedNumber, format, voice_id: voiceId || null })
      if (!mounted.current) return
      setJobs(current => [job, ...current.filter(item => item.id !== job.id)])
      toast.success('ส่งงานสร้างเสียงแล้ว')
    } catch (error) {
      if (mounted.current) setFormError(errorText(error))
      void refresh(true)
    } finally {
      submittingRef.current = false
      if (mounted.current) setSubmitting(false)
    }
  }

  const count = Array.from(text).length
  const selectClass = 'h-9 w-full rounded-lg border border-input bg-background px-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50'

  return (
    <div className="mx-auto flex w-full max-w-7xl flex-col gap-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="flex size-12 items-center justify-center rounded-xl bg-primary/10 text-primary"><AudioLines className="size-6" /></div>
          <div>
            <h2 className="text-xl font-semibold">สร้างเสียงพูด</h2>
            <p className="text-sm text-muted-foreground">เปลี่ยนข้อความภาษาไทยเป็นเสียงพูดด้วย Dots TTS ผ่าน ComfyUI</p>
          </div>
        </div>
        <Button variant="outline" onClick={() => { setChecking(true); void refresh(true) }} disabled={checking}>
          <RefreshCw className={cn('size-4', checking && 'animate-spin')} /> ตรวจสอบระบบ
        </Button>
      </div>

      <div role="status" className="flex items-start gap-2 rounded-xl border border-border bg-card p-4 text-sm">
        {checking ? <Loader2 className="size-4 shrink-0 animate-spin" /> : status?.ready ? <CheckCircle2 className="size-4 shrink-0 text-primary" /> : <Volume2 className="size-4 shrink-0" />}
        <div className="flex min-w-0 flex-col gap-1">
          <span>{checking ? 'กำลังตรวจสอบ ComfyUI และ Dots TTS…' : status?.message ?? 'ยังตรวจสอบบริการเสียงไม่ได้'}</span>
          {status && !status.ready && status.connected && (
            <span className="text-muted-foreground">ดูวิธีติดตั้งใน README หัวข้อสร้างเสียงพูด จากนั้นรีสตาร์ต ComfyUI แล้วกดตรวจสอบระบบ</span>
          )}
          <span className="text-xs text-muted-foreground">ครั้งแรกของแต่ละโมเดลจะดาวน์โหลดไฟล์จาก Hugging Face อาจใช้เวลาหลายนาที</span>
        </div>
      </div>
      {connectionError && <p role="alert" className="break-words text-sm text-destructive">{connectionError} — ระบบจะลองเชื่อมต่ออีกครั้งอัตโนมัติ</p>}

      <div className="grid min-w-0 items-start gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <Card>
          <CardHeader>
            <CardTitle>ข้อความที่ต้องการให้อ่าน</CardTitle>
            <CardDescription>ภาษาไทยเป็นหลัก เหมาะกับบทบรรยายและข้อความสั้น</CardDescription>
          </CardHeader>
          <div className="px-4">
            <VoicePicker voices={voices} selectedId={voiceId} cloningReady={Boolean(status?.voice_cloning_ready)}
              onSelect={setVoiceId}
              onSaved={voice => { voicesVersion.current++; setVoices(current => [voice, ...current.filter(item => item.id !== voice.id)]); setVoiceId(voice.id) }}
              onDeleted={id => { voicesVersion.current++; setVoices(current => current.filter(item => item.id !== id)); setVoiceId(current => current === id ? '' : current) }} />
          </div>
          <form onSubmit={submit}>
            <CardContent className="flex flex-col gap-5">
              <div className="flex flex-col gap-2">
                <label htmlFor="speech-text" className="text-sm font-medium">ข้อความภาษาไทย</label>
                <Textarea id="speech-text" rows={9} value={text} onChange={event => setText(event.target.value)}
                  placeholder="พิมพ์ข้อความ เช่น สวัสดีครับ ยินดีต้อนรับสู่สตูดิโอสร้างสรรค์ของเรา"
                  aria-describedby="speech-text-help" aria-invalid={count > MAX_TEXT} className="min-h-52 resize-y" required />
                <p id="speech-text-help" className={cn('text-right text-xs text-muted-foreground', count > MAX_TEXT && 'text-destructive')}>
                  {count.toLocaleString()} / {MAX_TEXT.toLocaleString()} ตัวอักษร
                </p>
              </div>
              <div className="flex flex-col gap-2">
                <label htmlFor="speech-model" className="text-sm font-medium">โมเดลเสียง</label>
                <select id="speech-model" value={model} onChange={event => setModel(event.target.value)} disabled={!status?.models.length} className={selectClass}>
                  {!status?.models.length && <option value="">ยังไม่พบโมเดล Dots TTS</option>}
                  {status?.models.map(item => <option value={item} key={item}>{item}</option>)}
                </select>
                <p className="text-xs text-muted-foreground">SOAR เน้นคุณภาพ · MF เน้นความเร็ว · BF16 ใช้หน่วยความจำน้อยกว่า FP32</p>
              </div>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="flex flex-col gap-2">
                  <label htmlFor="speech-format" className="text-sm font-medium">รูปแบบไฟล์</label>
                  <select id="speech-format" className={selectClass} value={format} onChange={event => setFormat(event.target.value as 'mp3' | 'flac')}>
                    <option value="mp3">MP3 — ขนาดเล็ก แชร์สะดวก</option>
                    <option value="flac">FLAC — เก็บคุณภาพเสียง</option>
                  </select>
                </div>
                <div className="flex flex-col gap-2">
                  <label htmlFor="speech-seed" className="text-sm font-medium">Seed</label>
                  <Input id="speech-seed" type="number" min={-1} max={2147483647} step={1} value={seed} onChange={event => setSeed(event.target.value)} required />
                  <p className="text-xs text-muted-foreground">-1 สุ่มใหม่ · ใช้ค่าเดิมเพื่อทำซ้ำกับข้อความเดิม</p>
                </div>
              </div>
              <p className="text-xs leading-relaxed text-muted-foreground">แต่ละงานมีเพดานเสียงประมาณ 160 วินาที ข้อความยาวควรแบ่งเป็นช่วง และตรวจฟังความครบถ้วนก่อนนำไปใช้ งานเสียงรอคิวร่วมกับงานวิดีโอใน ComfyUI</p>
              {formError && <p role="alert" className="break-words text-sm text-destructive">{formError}</p>}
            </CardContent>
            <CardFooter className="mt-5 justify-between gap-3">
              <span className="text-xs text-muted-foreground">{activeCount ? `${activeCount} งานกำลังประมวลผลหรือรอคิว` : 'ประมวลผลด้วยโมเดลบน ComfyUI'}</span>
              <Button type="submit" disabled={!status?.ready || !model || !text.trim() || count > MAX_TEXT || submitting || Boolean(voiceId && (!status?.voice_cloning_ready || !voices.some(voice => voice.id === voiceId)))}>
                {submitting ? <Loader2 className="size-4 animate-spin" /> : <AudioLines className="size-4" />}
                {submitting ? 'กำลังส่งงาน…' : 'สร้างเสียงพูด'}
              </Button>
            </CardFooter>
          </form>
        </Card>

        <section aria-label="ประวัติการสร้างเสียง" className="flex min-w-0 flex-col gap-4">
          <div className="flex items-center justify-between gap-3">
            <h3 className="font-semibold">ประวัติเสียงพูด</h3>
            <span className="text-xs text-muted-foreground">{jobs.length} งาน</span>
          </div>
          {jobs.length === 0 && (
            <Card><CardContent className="flex flex-col items-center gap-3 py-10 text-center">
              <Volume2 className="size-9 text-muted-foreground" />
              <p className="text-sm text-muted-foreground">เสียงที่สร้างจะแสดงที่นี่<br />ฟังตัวอย่างและดาวน์โหลดได้ทันทีเมื่อเสร็จ</p>
            </CardContent></Card>
          )}
          {jobs.map(job => (
            <Card key={job.id}>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className={cn('inline-flex items-center gap-1.5 rounded-full bg-muted px-2.5 py-1 text-xs', job.status === 'FAILED' && 'text-destructive')}>
                    {isActive(job) && <Loader2 className="size-3 animate-spin" />}{labels[job.status]}
                  </span>
                  <time className="text-xs text-muted-foreground" dateTime={job.created_at}>{new Date(job.created_at).toLocaleString('th-TH')}</time>
                </div>
                <CardDescription className="mt-2 line-clamp-3 whitespace-pre-wrap break-words">{job.text}</CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-3">
                {job.status === 'DONE' && job.audio_path ? (
                  <audio controls preload="none" className="w-full" src={speechAudioUrl(job.id)} aria-label={`เสียงพูด: ${job.text.slice(0, 50)}`} />
                ) : <p className={cn('break-words text-sm text-muted-foreground', job.error && 'text-destructive')}>{job.error ?? job.message}</p>}
                {job.connection_error && <p className="break-words text-xs text-destructive">กำลังรอเชื่อมต่อใหม่: {job.connection_error}</p>}
                {job.voice_name && <p className="break-words text-xs text-muted-foreground">เสียงต้นแบบ: {job.voice_gender ? voiceGenderLabels[job.voice_gender] : ''} · {job.voice_name}</p>}
                <p className="break-words text-xs text-muted-foreground">{job.model} · Seed {job.seed} · {job.format.toUpperCase()}</p>
              </CardContent>
              <CardFooter className="flex-wrap justify-end gap-2">
                <Button variant="outline" size="sm" onClick={() => { setText(job.text); setSeed(String(job.seed)); setFormat(job.format); setVoiceId(job.voice_id ?? ''); if (job.voice_id && !voices.some(voice => voice.id === job.voice_id)) setFormError('เสียงต้นแบบของงานนี้ถูกลบแล้ว กรุณาเลือกเสียงใหม่'); else setFormError(''); if (status?.models.includes(job.model)) setModel(job.model); document.getElementById('speech-text')?.focus() }}>ใช้ข้อความนี้</Button>
                {job.status === 'DONE' && job.audio_path && (
                  <a href={speechAudioUrl(job.id, true)} className="inline-flex items-center gap-1.5 rounded-lg bg-primary px-3 py-1.5 text-sm text-primary-foreground"><Download className="size-4" />ดาวน์โหลด</a>
                )}
              </CardFooter>
            </Card>
          ))}
        </section>
      </div>
    </div>
  )
}
