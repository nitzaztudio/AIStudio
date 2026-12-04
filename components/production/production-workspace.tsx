'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import Link from 'next/link'
import { ArrowRight, CheckCircle2, Download, FileJson, Loader2, Play, RefreshCw, Save } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { cn } from '@/lib/utils'
import { uploadReferenceFiles } from '@/lib/backend'
import {
  PRODUCTION_STAGES, JOB_LABELS, ProductionApiError, parseProductionGraph, productionApi, productionUrl,
  type Capabilities, type Preflight, type ProductionJob, type ProductionRun, type ProductionStage, type WorkflowProfile,
} from '@/lib/production'

const PENDING_KEY = 'h3-production-pending-v1'
const panel = 'rounded-xl border border-border bg-card p-4 sm:p-5'
const selectStyle = 'h-10 w-full min-w-0 rounded-lg border border-input bg-background px-3 text-sm'
const pretty = (value: unknown) => JSON.stringify(value, null, 2)

export function ProductionWorkspace() {
  const [stage, setStage] = useState<ProductionStage>('score')
  const [profiles, setProfiles] = useState<WorkflowProfile[]>([])
  const [jobs, setJobs] = useState<ProductionJob[]>([])
  const [selectedId, setSelectedId] = useState('')
  const [name, setName] = useState('')
  const [text, setText] = useState('')
  const [check, setCheck] = useState<Preflight | null>(null)
  const [capabilities, setCapabilities] = useState<Capabilities | null>(null)
  const [busy, setBusy] = useState<string | null>('load')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [videoPath, setVideoPath] = useState('')
  const [pairId, setPairId] = useState('')
  const [pending, setPending] = useState<ProductionRun | null>(null)
  const [inputNames, setInputNames] = useState<string[]>([])
  const running = useRef(false)
  const fileInput = useRef<HTMLInputElement>(null)

  const reload = useCallback(async () => {
    const [nextProfiles, nextJobs] = await Promise.all([
      productionApi<WorkflowProfile[]>('/profiles'), productionApi<ProductionJob[]>('/jobs'),
    ])
    setProfiles(nextProfiles); setJobs(nextJobs)
  }, [])

  useEffect(() => {
    let mounted = true
    Promise.all([productionApi<WorkflowProfile[]>('/profiles'), productionApi<ProductionJob[]>('/jobs')])
      .then(([nextProfiles, nextJobs]) => {
        if (!mounted) return
        setProfiles(nextProfiles); setJobs(nextJobs)
        try {
          const stored = JSON.parse(sessionStorage.getItem(PENDING_KEY) || 'null')
          if (stored?.profile_id && stored?.request_id && typeof stored.label === 'string') setPending(stored)
        } catch { /* Storage may be unavailable; durable jobs remain on the backend. */ }
      })
      .catch((cause) => { if (mounted) setError(`เชื่อมต่อ Production ไม่สำเร็จ: ${cause.message} — เปิด backend รุ่นล่าสุดแล้วกดโหลดใหม่`) })
      .finally(() => { if (mounted) setBusy(null) })
    return () => { mounted = false }
  }, [])

  async function act(label: string, operation: () => Promise<void>) {
    if (running.current) return
    running.current = true; setBusy(label); setError(''); setNotice('')
    try { await operation() }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'ทำงานไม่สำเร็จ') }
    finally { running.current = false; setBusy(null) }
  }

  const selected = profiles.find((profile) => profile.id === selectedId)
  const saved = selected && name === selected.name && stage === selected.stage && text === pretty(selected.workflow)
  const currentStage = PRODUCTION_STAGES.find((item) => item.id === stage)!

  function loadProfile(id: string) {
    const profile = profiles.find((row) => row.id === id)
    setSelectedId(id); setCheck(null)
    setName(profile?.name ?? ''); setText(profile ? pretty(profile.workflow) : '')
  }

  async function submit(request: ProductionRun) {
    // Keep this ID until the server acknowledges it, including transport errors/reloads.
    setPending(request)
    try { sessionStorage.setItem(PENDING_KEY, JSON.stringify(request)) } catch { /* optional recovery */ }
    let job: ProductionJob
    try { job = await productionApi<ProductionJob>('/jobs', request) }
    catch (cause) {
      // An explicit validation rejection occurs before enqueue. Transport errors
      // remain ambiguous and must keep the original request ID for recovery.
      if (cause instanceof ProductionApiError && [400, 404, 409, 422].includes(cause.status)) {
        setPending(null)
        try { sessionStorage.removeItem(PENDING_KEY) } catch { /* optional recovery */ }
      }
      throw cause
    }
    setJobs((rows) => [job, ...rows.filter((row) => row.id !== job.id)])
    setPending(null)
    try { sessionStorage.removeItem(PENDING_KEY) } catch { /* optional recovery */ }
    setNotice(job.status === 'uncertain' ? 'ยังไม่ยืนยันการรับงาน ตรวจคิว ComfyUI ก่อนเริ่มคำสั่งใหม่' : 'ส่งงานให้ ComfyUI แล้ว กดตรวจสถานะเพื่อเก็บผลลัพธ์')
  }

  function exportPair(path: string) {
    return act('pair', async () => {
      const result = await productionApi<{ id: string }>('/pairs', { video_path: path })
      setPairId(result.id); setNotice('ดึงเฟรมต้น–ท้ายแล้ว ดาวน์โหลด ZIP เพื่อให้ Claude ตรวจภาพเป็นคู่')
    })
  }

  return <div className="mx-auto flex max-w-6xl flex-col gap-5 pb-8">
    <header className="flex flex-wrap items-start justify-between gap-4">
      <div className="flex flex-col gap-2">
        <p className="text-xs font-medium uppercase tracking-widest text-muted-foreground">H3 Studio · Production</p>
        <h1 className="text-2xl font-semibold tracking-tight">Production Pipeline</h1>
        <p className="max-w-2xl text-sm text-muted-foreground">แกะทำนอง → สร้างเพลง → ภาพและตัวละคร → วิดีโอ → ตรวจคู่เฟรม → ตัดต่อ</p>
      </div>
      <Button variant="outline" disabled={!!busy} onClick={() => void act('load', reload)}><RefreshCw />โหลดใหม่</Button>
    </header>

    <div className="flex flex-wrap gap-3 text-sm">
      <Link className="inline-flex items-center gap-1 text-primary underline-offset-4 hover:underline" href="/story">เขียนเรื่อง / นำเข้าจาก Claude <ArrowRight className="size-3" /></Link>
      <Link className="inline-flex items-center gap-1 text-primary underline-offset-4 hover:underline" href="/projects">ตัวละครในโปรเจกต์ <ArrowRight className="size-3" /></Link>
      <Link className="inline-flex items-center gap-1 text-primary underline-offset-4 hover:underline" href="/editor">เปิด Auto Video Editor <ArrowRight className="size-3" /></Link>
    </div>

    {error && <div role="alert" className="whitespace-pre-wrap break-words rounded-lg border border-destructive/40 bg-destructive/5 p-4 text-sm text-destructive">{error}</div>}
    {notice && <p role="status" className="rounded-lg border border-border bg-muted p-3 text-sm">{notice}</p>}
    {pending && <div className={cn(panel, 'flex flex-wrap items-center justify-between gap-3')}>
      <p className="max-w-xl text-sm">มีคำสั่งที่ยังไม่ได้รับคำตอบ ยืนยันคำสั่งเดิมเพื่อตรวจผลโดยใช้รหัสเดิม ป้องกันการสร้างซ้ำ</p>
      <Button disabled={!!busy} variant="outline" onClick={() => void act('run', () => submit(pending))}>ตรวจคำสั่งเดิม</Button>
    </div>}

    <section className={panel} aria-label="ลำดับการผลิต">
      <label className="flex flex-col gap-2 text-sm font-medium" htmlFor="production-stage">เลือกขั้นตอน
        <select id="production-stage" className={selectStyle} value={stage} disabled={!!busy} onChange={(event) => {
          setStage(event.target.value as ProductionStage); setSelectedId(''); setName(''); setText(''); setCheck(null)
        }}>
          {PRODUCTION_STAGES.map((item, index) => <option key={item.id} value={item.id}>{index + 1}. {item.title} · {item.model}</option>)}
        </select>
      </label>
      <p className="mt-3 text-sm text-muted-foreground">{currentStage.description} — แต่ละขั้นสั่งทำแยกกัน แล้วนำผลลัพธ์ไปใช้ขั้นถัดไป</p>
      <label className="mt-4 flex flex-col gap-2 text-sm" htmlFor="production-input">อัปโหลดเสียงต้นฉบับ / ภาพอ้างอิงเข้า ComfyUI
        <Input id="production-input" type="file" accept="image/png,image/jpeg,image/webp,.wav,.mp3,.flac,.ogg,.m4a" disabled={!!busy} onChange={(event) => {
          const file = event.target.files?.[0]
          if (file) void act('upload', async () => {
            if (file.size > 100 * 1024 * 1024) throw new Error('ไฟล์ต้องไม่เกิน 100 MB')
            const uploaded = await uploadReferenceFiles([file])
            setInputNames((rows) => [...uploaded.map((row) => row.stored_filename), ...rows])
            setCheck(null); setNotice('อัปโหลดแล้ว นำชื่อไฟล์ที่แสดงไปใส่ input audio หรือ image ใน workflow')
          })
          event.target.value = ''
        }} />
      </label>
      {inputNames.length > 0 && <p className="mt-2 whitespace-pre-wrap break-all rounded-lg bg-muted p-3 font-mono text-xs">{inputNames.join('\n')}</p>}
      <div className="mt-4 flex flex-wrap items-center gap-3">
        <Button variant="outline" disabled={!!busy} onClick={() => void act('capabilities', async () => setCapabilities(await productionApi<Capabilities>('/capabilities')))}>ตรวจ node และรายชื่อโมเดลในเครื่อง</Button>
        <span className="text-xs text-muted-foreground">ชื่อขั้นตอนเป็นป้ายกำกับ รุ่นโมเดลจริงขึ้นกับ workflow ที่นำเข้า</span>
      </div>
      {capabilities && <details className="mt-4 rounded-lg bg-muted p-3 text-sm" open>
        <summary className="cursor-pointer font-medium">ข้อมูลจาก ComfyUI</summary>
        <div className="mt-3 flex flex-col gap-2">
          {capabilities.stages[stage].map((node) => <p key={node.name} className="break-all">{node.installed ? '✓ ติดตั้ง node แล้ว' : 'ยังไม่มี node'}: {node.name}</p>)}
          <p className="text-muted-foreground">{capabilities.note}</p>
          {Object.entries(capabilities.models).map(([loader, models]) => <div key={loader}><strong>{loader}</strong><p className="whitespace-pre-wrap break-all text-xs text-muted-foreground">{models.length ? models.join('\n') : 'ไม่พบไฟล์ใน loader นี้'}</p></div>)}
        </div>
      </details>}
    </section>

    <section className={cn(panel, 'flex flex-col gap-4')} aria-label="ตั้งค่า workflow">
      <div><h2 className="font-semibold">Workflow · {currentStage.model}</h2><p className="mt-1 text-sm text-muted-foreground">Export แบบ API JSON จาก ComfyUI แล้วนำเข้าที่นี่ แก้ prompt, เนื้อเพลง, ABC และชื่อ input ใน JSON ก่อนบันทึกเป็นชุดใหม่</p></div>
      <label className="flex flex-col gap-2 text-sm" htmlFor="production-profile">ชุดที่บันทึกไว้
        <select id="production-profile" className={selectStyle} value={selectedId} disabled={!!busy} onChange={(event) => loadProfile(event.target.value)}>
          <option value="">{profiles.some((row) => row.stage === stage) ? 'สร้างชุดใหม่ / นำเข้า workflow' : 'ยังไม่มี workflow สำหรับขั้นตอนนี้'}</option>
          {profiles.filter((row) => row.stage === stage).map((row) => <option key={row.id} value={row.id}>{row.name} · {new Date(row.created_at).toLocaleString('th-TH')}</option>)}
        </select>
      </label>
      <label className="flex flex-col gap-2 text-sm" htmlFor="production-name">ชื่อชุดงาน
        <Input id="production-name" value={name} maxLength={120} placeholder="เช่น เพลงตอนที่ 1 / ช็อต 03" disabled={!!busy} onChange={(event) => setName(event.target.value)} />
      </label>
      <div className="flex flex-wrap items-center gap-3">
        <input ref={fileInput} type="file" accept=".json,application/json" aria-label="ไฟล์ workflow API JSON" className="sr-only" onChange={(event) => {
          const file = event.target.files?.[0]
          if (file) void act('import', async () => {
            if (file.size > 2 * 1024 * 1024) throw new Error('ไฟล์ workflow ต้องไม่เกิน 2 MB')
            const graph = parseProductionGraph(await file.text())
            setText(pretty(graph)); setName(file.name.replace(/\.json$/i, '')); setSelectedId(''); setCheck(null)
          })
          event.target.value = ''
        }} />
        <Button disabled={!!busy} variant="outline" onClick={() => fileInput.current?.click()}><FileJson />นำเข้า API JSON</Button>
        <span className="text-xs text-muted-foreground">ต้องมี node บันทึกผลลัพธ์เป็นไฟล์ เช่น SaveImage / SaveAudio / SaveText</span>
      </div>
      <label className="flex flex-col gap-2 text-sm" htmlFor="production-graph">Workflow JSON
        <Textarea id="production-graph" value={text} spellCheck={false} className="min-h-64 max-h-[32rem] overflow-auto font-mono text-xs" placeholder="วาง API JSON ที่ส่งออกจาก ComfyUI" disabled={!!busy} onChange={(event) => { setText(event.target.value); setCheck(null) }} />
      </label>
      {check && <div role="status" className="flex flex-col gap-2 rounded-lg bg-muted p-3 text-sm">
        <p className="flex items-center gap-2 font-medium">{check.ready && <CheckCircle2 className="size-4" />}{check.ready ? `ตรวจผ่าน ${check.node_count} nodes` : 'ยังส่งงานไม่ได้'}</p>
        {check.errors.map((message, index) => <p className="break-words text-destructive" key={index}>{message}</p>)}
        <p className="text-xs text-muted-foreground">{check.note}</p>
      </div>}
      <div className="flex flex-wrap gap-2">
        <Button variant="outline" disabled={!!busy || !text.trim()} onClick={() => void act('preflight', async () => setCheck(await productionApi<Preflight>('/preflight', { workflow: parseProductionGraph(text) })))}>ตรวจ workflow กับ ComfyUI</Button>
        <Button variant="secondary" disabled={!!busy || !name.trim() || !text.trim()} onClick={() => void act('save', async () => {
          const profile = await productionApi<WorkflowProfile>('/profiles', { name: name.trim(), stage, workflow: parseProductionGraph(text) })
          setProfiles((rows) => [profile, ...rows]); setSelectedId(profile.id); setName(profile.name); setText(pretty(profile.workflow)); setNotice('บันทึกชุดใหม่แล้ว ยังไม่ได้สั่งสร้าง')
        })}><Save />บันทึกชุดใหม่</Button>
        <Button disabled={!!busy || !saved || !!pending} onClick={() => void act('run', () => submit({ profile_id: selectedId, request_id: crypto.randomUUID(), label: name }))}><Play />ส่งงานให้ ComfyUI</Button>
      </div>
      {!saved && text && <p className="text-xs text-muted-foreground">บันทึกชุดใหม่ก่อนสั่งสร้าง ระบบจะตรวจ node และตัวเลือกอีกครั้งก่อนส่งงาน</p>}
    </section>

    <section className={cn(panel, 'flex flex-col gap-4')} aria-label="ผลการผลิต">
      <h2 className="font-semibold">งานและผลลัพธ์ <span className="text-sm font-normal text-muted-foreground">({jobs.length})</span></h2>
      {!jobs.length && <p className="py-6 text-center text-sm text-muted-foreground">ยังไม่มีงาน ผลลัพธ์จะถูกเก็บไว้บน backend และเปิดต่อหลังรีสตาร์ตได้</p>}
      {jobs.map((job) => <article key={job.id} className="flex flex-col gap-3 rounded-lg border border-border p-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0"><h3 className="break-words text-sm font-medium">{job.label || job.name}</h3><p className="mt-1 text-xs text-muted-foreground">{JOB_LABELS[job.status]} · {PRODUCTION_STAGES.find((item) => item.id === job.stage)?.title}</p>
            {job.prompt_id && <p className="mt-1 break-all font-mono text-xs text-muted-foreground">ComfyUI: {job.prompt_id}</p>}
          </div>
          {['queued', 'collecting'].includes(job.status) && <Button size="sm" variant="outline" disabled={!!busy} onClick={() => void act('refresh', async () => {
            const updated = await productionApi<ProductionJob>(`/jobs/${job.id}/refresh`, {})
            setJobs((rows) => rows.map((row) => row.id === updated.id ? updated : row))
          })}><RefreshCw />ตรวจสถานะ / เก็บผลลัพธ์</Button>}
        </div>
        {job.error && <p className="whitespace-pre-wrap break-words text-xs text-destructive">{job.error}</p>}
        {job.warnings?.map((warning, index) => <p key={index} className="whitespace-pre-wrap break-words text-xs text-muted-foreground">{warning}</p>)}
        {job.assets.map((asset) => <div key={asset.index} className="flex flex-wrap items-center gap-3 rounded-lg bg-muted/60 p-3">
          <a className="inline-flex min-w-0 items-center gap-2 break-all text-sm text-primary hover:underline" href={productionUrl(`/jobs/${job.id}/assets/${asset.index}`)}><Download className="size-4 shrink-0" />{asset.filename}</a>
          {/\.(png|jpe?g|webp|mp4|webm|mov|mkv)$/i.test(asset.filename) && <Button size="sm" variant="outline" disabled={!!busy} onClick={() => void act('editor', async () => {
            await productionApi(`/jobs/${job.id}/editor`, { asset_index: asset.index, image_seconds: 5 })
            setNotice('เพิ่มในคลัง Auto Video Editor แล้ว เปิด Editor แล้วเลือกเพิ่มคลิปจากคลังสื่อได้เลย')
          })}>เพิ่มในคลัง Editor</Button>}
          {/\.(mp4|webm|mov|mkv)$/i.test(asset.filename) && <Button size="sm" variant="outline" disabled={!!busy} onClick={() => void exportPair(asset.path)}>เตรียมคู่เฟรมให้ Claude</Button>}
          {/\.(wav|mp3|flac|ogg|m4a)$/i.test(asset.filename) && <p className="text-xs text-muted-foreground">ดาวน์โหลดแล้วเพิ่มในแท็บเสียงของ Editor</p>}
        </div>)}
      </article>)}
    </section>

    <section className={cn(panel, 'flex flex-col gap-3')} aria-label="ตรวจคู่เฟรม">
      <h2 className="font-semibold">ตรวจความต่อเนื่องด้วยคู่เฟรม</h2>
      <p className="text-sm text-muted-foreground">ดึงภาพต้น–ท้าย 2 ภาพต่อคลิป พร้อมคำสั่งสำหรับ Claude เป็น ZIP ขั้นตอนนี้เตรียมไฟล์ให้ตรวจ ยังไม่ได้ส่งภาพหรือเรียก Claude อัตโนมัติ</p>
      <label htmlFor="pair-video" className="text-sm">พาธวิดีโอในคลัง H3</label>
      <Input id="pair-video" placeholder="videos/ชื่อคลิป.mp4" value={videoPath} disabled={!!busy} onChange={(event) => { setVideoPath(event.target.value); setPairId('') }} />
      <div className="flex flex-wrap gap-3">
        <Button variant="outline" disabled={!!busy || !videoPath.trim()} onClick={() => void exportPair(videoPath.trim())}>เตรียมคู่เฟรม</Button>
        {pairId && <a className="inline-flex items-center gap-2 text-sm text-primary hover:underline" href={productionUrl(`/pairs/${pairId}/download`)}><Download className="size-4" />ดาวน์โหลดชุดตรวจคู่เฟรม</a>}
      </div>
    </section>
    {busy && <p role="status" className="flex items-center gap-2 text-sm text-muted-foreground"><Loader2 className="size-4 animate-spin" />กำลังทำงาน… การเก็บผลลัพธ์อาจใช้เวลาตามขนาดไฟล์</p>}
  </div>
}
