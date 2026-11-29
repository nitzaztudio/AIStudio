'use client'

import { useEffect, useRef, useState } from 'react'
import { Download, LoaderCircle, RefreshCw, X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { getMediaUrl } from '@/lib/backend'
import { cancelEditorJob, editorDownloadUrl, retryEditorJob, syncEditorHistory, type EditorJob } from '@/lib/editor'

const stages: Record<string, string> = {
  queued: 'รอคิว', preparing: 'ตรวจสอบ Shot', assembling_audio: 'เตรียมเสียง', loading_model: 'โหลดโมเดล / ดาวน์โหลดครั้งแรก',
  transcribing: 'กำลังถอดเสียง', rendering: 'กำลังรวมคลิปและปรับเสียง', finalizing: 'เตรียมไฟล์ส่งออก',
  completed: 'สำเร็จ', failed: 'ล้มเหลว', cancelled: 'ยกเลิกแล้ว', interrupted: 'Backend หยุดระหว่างทำงาน',
}

export function EditorJobs({ jobs, error, onRefresh }: { jobs: EditorJob[]; error: string; onRefresh: () => Promise<void> }) {
  const attempted = useRef(new Set<string>())
  const [history, setHistory] = useState<Record<string, 'saved' | 'failed'>>({})
  const [busy, setBusy] = useState<string | null>(null)
  const [actionError, setActionError] = useState('')
  useEffect(() => {
    for (const job of jobs) {
      if (job.status === 'completed' && job.kind === 'export' && !job.history_synced && job.files_available && !attempted.current.has(job.id)) {
        attempted.current.add(job.id)
        void syncEditorHistory(job).then(() => setHistory(h => ({ ...h, [job.id]: 'saved' })))
          .catch(() => setHistory(h => ({ ...h, [job.id]: 'failed' })))
      }
    }
  }, [jobs])
  async function action(job: EditorJob, kind: 'cancel' | 'retry' | 'history') {
    setBusy(job.id); setActionError('')
    try {
      if (kind === 'cancel') await cancelEditorJob(job.id)
      else if (kind === 'retry') await retryEditorJob(job.id)
      else { await syncEditorHistory(job); setHistory(h => ({ ...h, [job.id]: 'saved' })) }
      await onRefresh()
    } catch (e) { setActionError(e instanceof Error ? e.message : 'ดำเนินการไม่สำเร็จ') }
    finally { setBusy(null) }
  }
  return <Card>
    <CardHeader>
      <CardTitle>คิวและไฟล์ส่งออก</CardTitle>
      <CardDescription>งานทำต่อบน backend เมื่อเปลี่ยนหน้าเว็บ • ประมวลผลทีละงาน</CardDescription>
    </CardHeader>
    <CardContent className="flex flex-col gap-3">
      <Button variant="outline" size="sm" onClick={() => void onRefresh()}><RefreshCw data-icon="inline-start" />รีเฟรชคิว</Button>
      {error || actionError ? <p role="alert" className="text-sm text-destructive">{error || actionError}</p> : null}
      {!jobs.length ? <p className="text-sm text-muted-foreground">ยังไม่มีงานตัดต่อ</p> : null}
      {jobs.slice(0, 30).map(job => <article key={job.id} className="flex min-w-0 flex-col gap-3 rounded-lg border border-border p-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="min-w-0"><p className="break-words font-medium">{job.snapshot.title}</p><p className="text-xs text-muted-foreground">{job.kind === 'export' ? 'ส่งออก MP4' : 'สร้างซับ'} · {new Date(job.created_at).toLocaleString('th-TH')}</p></div>
          <Badge variant={job.status === 'failed' ? 'destructive' : 'secondary'}>{stages[job.stage] || job.stage}</Badge>
        </div>
        {job.status === 'running' ? <p role="status" className="flex items-center gap-2 text-sm text-muted-foreground"><LoaderCircle className="size-4 animate-spin" />{job.cancel_requested ? 'กำลังยกเลิกและล้างไฟล์ชั่วคราว…' : 'กำลังประมวลผลบนเครื่อง…'}</p> : null}
        {job.error ? <p role="alert" className="max-h-32 overflow-auto whitespace-pre-wrap break-words text-xs text-destructive">{job.error}</p> : null}
        {job.kind === 'transcribe' && job.status === 'completed' ? <p className="text-sm text-muted-foreground">{job.result?.segments?.length ? `พบซับ ${job.result.segments.length} ช่วง` : 'ไม่พบเสียงพูด จึงไม่มีข้อความซับ'}{job.result?.applied === false ? ' · ร่างถูกแก้ไขแล้ว ผลงานนี้จึงไม่เขียนทับร่าง กรุณาสร้างซับใหม่' : ' · บันทึกซับในร่างแล้ว'}</p> : null}
        {job.result?.video_path && job.files_available ? <>
          <video controls preload="none" className="max-h-80 w-full rounded-lg bg-muted" src={getMediaUrl(job.result.video_path) || undefined} poster={getMediaUrl(job.result.thumbnail_path) || undefined} aria-label={`ผลลัพธ์ ${job.snapshot.title}`} />
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <a className="inline-flex items-center gap-1 text-primary underline" href={editorDownloadUrl(job.id, 'video')}><Download className="size-4" />ดาวน์โหลด MP4</a>
            {job.result.subtitle_path ? <a className="text-primary underline" href={editorDownloadUrl(job.id, 'subtitles')}>ดาวน์โหลด SRT</a> : null}
            <span className="text-muted-foreground">{job.result.duration.toFixed(1)} วินาที</span>
          </div>
          {history[job.id] === 'failed' ? <div className="flex flex-wrap items-center gap-2"><p className="text-xs text-destructive">ไฟล์ส่งออกพร้อมใช้ แต่ยังบันทึกประวัติไม่ได้</p><Button size="sm" variant="outline" disabled={busy === job.id} onClick={() => void action(job, 'history')}>ลองบันทึกประวัติอีกครั้ง</Button></div> : <p className="text-xs text-muted-foreground">{job.history_synced || history[job.id] === 'saved' ? 'บันทึกในคลังมีเดียแล้ว' : 'กำลังบันทึกประวัติ…'}</p>}
        </> : null}
        {job.result?.video_path && !job.files_available ? <p className="text-xs text-muted-foreground">ไฟล์ผลลัพธ์ถูกลบหรือย้ายแล้ว</p> : null}
        {job.status === 'queued' || job.status === 'running' ? <Button size="sm" variant="outline" disabled={busy === job.id || job.cancel_requested} onClick={() => void action(job, 'cancel')}><X data-icon="inline-start" />ยกเลิกงาน</Button> : null}
        {job.status === 'failed' || job.status === 'cancelled' ? <Button size="sm" variant="outline" disabled={busy === job.id} onClick={() => void action(job, 'retry')}><RefreshCw data-icon="inline-start" />ลองใหม่ด้วยค่าจากงานนี้</Button> : null}
      </article>)}
    </CardContent>
  </Card>
}
