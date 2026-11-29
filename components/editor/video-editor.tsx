'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { toast } from 'sonner'
import { EditorWorkspace } from '@/components/editor/editor-workspace'
import { EditorJobs } from '@/components/editor/editor-jobs'
import { EDITOR_RECOVERY_KEY, mergeEditorTranscription } from '@/lib/editor-draft'
import {
  editorStatus, editorDrafts, editorDraft, editorJobs, saveEditorDraft, duplicateEditorDraft,
  submitEditorJob, deleteEditorDraft, emptyEditor,
  type EditorCapabilities, type EditorDraft, type EditorInput, type EditorJob,
  type EditorLibraryShot, type EditorProject,
} from '@/lib/editor'

const message = (e: unknown) => e instanceof Error ? e.message : 'ดำเนินการไม่สำเร็จ'

export function VideoEditor() {
  const [input, setInput] = useState<EditorInput>(emptyEditor)
  const [id, setId] = useState<string>()
  const [dirty, setDirty] = useState(false)
  const [drafts, setDrafts] = useState<EditorDraft[]>([])
  const [jobs, setJobs] = useState<EditorJob[]>([])
  const [caps, setCaps] = useState<EditorCapabilities | null>(null)
  const [shots, setShots] = useState<EditorLibraryShot[]>([])
  const [projects, setProjects] = useState<EditorProject[]>([])
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [libraryError, setLibraryError] = useState('')
  const [queueError, setQueueError] = useState('')
  const current = useRef<{ id?: string; dirty: boolean; saved: EditorDraft | null }>({ dirty: false, saved: null })
  const actionBusy = useRef(false)
  const seenTranscriptions = useRef(new Set<string>())
  const mounted = useRef(false)
  const localInput = useRef<EditorInput>(emptyEditor())
  const history = useRef<{ past: EditorInput[]; future: EditorInput[] }>({ past: [], future: [] })
  const [historyState, setHistoryState] = useState({ canUndo: false, canRedo: false })
  function resetHistory() {
    history.current = { past: [], future: [] }
    setHistoryState({ canUndo: false, canRedo: false })
  }
  function restoreHistory(direction: 'undo' | 'redo') {
    const from = direction === 'undo' ? history.current.past : history.current.future
    const to = direction === 'undo' ? history.current.future : history.current.past
    const previous = from.pop()
    if (!previous) return
    to.push(localInput.current)
    const next = { ...previous, revision: current.current.saved?.revision ?? previous.revision }
    current.current.dirty = true
    localInput.current = next
    setInput(next); setDirty(true); persistRecovery(next)
    setHistoryState({ canUndo: history.current.past.length > 0, canRedo: history.current.future.length > 0 })
  }

  function persistRecovery(value: EditorInput) {
    try { sessionStorage.setItem(EDITOR_RECOVERY_KEY, JSON.stringify({ input: value, id: current.current.id, saved: current.current.saved })) } catch { /* Form remains editable when storage is unavailable. */ }
  }

  const replace = useCallback((draft: EditorDraft, clearHistory = true) => {
    if (clearHistory) {
      history.current = { past: [], future: [] }
      setHistoryState({ canUndo: false, canRedo: false })
    }
    current.current = { id: draft.id, dirty: false, saved: draft }
    localInput.current = draft
    try { sessionStorage.removeItem(EDITOR_RECOVERY_KEY) } catch { /* Storage may be unavailable. */ }
    setId(draft.id); setInput(draft); setDirty(false)
    setDrafts(all => [draft, ...all.filter(d => d.id !== draft.id)])
  }, [])

  function update(changes: Partial<EditorInput>, timeline = false) {
    history.current.past.push(localInput.current)
    if (history.current.past.length > 100) history.current.past.shift()
    history.current.future = []
    setHistoryState({ canUndo: true, canRedo: false })
    current.current.dirty = true
    setDirty(true)
    const next = { ...localInput.current, ...changes, ...(timeline ? {
      subtitles: [], subtitle_key: null, subtitle_duration: null, burn_subtitles: false,
    } : {}) }
    localInput.current = next
    setInput(next)
    persistRecovery(next)
  }

  const refreshJobs = useCallback(async () => {
    try {
      const next = await editorJobs()
      if (!mounted.current) return
      setJobs(next); setQueueError('')
      for (const job of next) {
        if (job.kind !== 'transcribe' || job.status !== 'completed' || seenTranscriptions.current.has(job.id)) continue
        if (job.result?.applied && current.current.id === job.draft_id) {
          const draft = await editorDraft(job.draft_id)
          if (mounted.current && current.current.id === draft.id) {
            if (!current.current.dirty && draft.revision >= (current.current.saved?.revision || 0)) replace(draft)
            else {
              const merged = mergeEditorTranscription(localInput.current, current.current.saved, draft, job)
              if (merged) {
                current.current.saved = draft
                localInput.current = merged
                setInput(merged)
                try { sessionStorage.setItem(EDITOR_RECOVERY_KEY, JSON.stringify({ input: merged, id: draft.id, saved: draft })) } catch { /* Best effort recovery. */ }
              }
            }
          }
        }
        seenTranscriptions.current.add(job.id)
      }
    } catch (e) { if (mounted.current) setQueueError(message(e)) }
  }, [replace])

  const loadLibrary = useCallback(async () => {
    try {
      const [historyResponse, projectResponse] = await Promise.all([fetch('/api/history?limit=500'), fetch('/api/projects')])
      if (!historyResponse.ok || !projectResponse.ok) throw new Error('โหลดคลัง Shot หรือโปรเจกต์ไม่สำเร็จ กดรีเฟรชเพื่อลองอีกครั้ง')
      const [history, allProjects] = await Promise.all([historyResponse.json(), projectResponse.json()])
      if (!mounted.current) return
      setLibraryError('')
      setShots((history as EditorLibraryShot[]).filter(s => s.status === 'DONE' && s.videoPath))
      setProjects(allProjects)
    } catch (e) { if (mounted.current) setLibraryError(message(e)) }
    finally { if (mounted.current) setLoading(false) }
  }, [])

  useEffect(() => {
    mounted.current = true
    void Promise.resolve().then(loadLibrary)
    void Promise.resolve().then(() => {
      try {
        const raw = sessionStorage.getItem(EDITOR_RECOVERY_KEY)
        if (raw) {
          const recovered = JSON.parse(raw)
          if (recovered.input && Array.isArray(recovered.input.shots) && Array.isArray(recovered.input.subtitles) && typeof recovered.input.title === 'string') {
            localInput.current = recovered.input
            current.current = { id: recovered.id, dirty: true, saved: recovered.saved || null }
            setInput(recovered.input); setId(recovered.id); setDirty(true)
          }
        }
      } catch { /* Ignore invalid browser recovery data. */ }
    }).then(refreshJobs)
    void Promise.all([editorStatus(), editorDrafts()]).then(([status, saved]) => {
      if (mounted.current) { setCaps(status); setDrafts(saved) }
    }).catch(e => { if (mounted.current) setError(message(e)) })
    let pending = false
    const timer = setInterval(() => {
      if (pending) return
      pending = true
      void refreshJobs().finally(() => { pending = false })
    }, 2500)
    const unload = (event: BeforeUnloadEvent) => {
      if (current.current.dirty) { event.preventDefault(); event.returnValue = '' }
    }
    window.addEventListener('beforeunload', unload)
    return () => { mounted.current = false; clearInterval(timer); window.removeEventListener('beforeunload', unload) }
  }, [loadLibrary, refreshJobs])

  async function perform(fn: () => Promise<void>) {
    if (actionBusy.current) return
    actionBusy.current = true; setBusy(true); setError('')
    try { await fn() } catch (e) { setError(message(e)); toast.error(message(e)) }
    finally { actionBusy.current = false; setBusy(false) }
  }
  async function save() {
    if (caps?.tools_version !== 3) throw new Error('กรุณารีสตาร์ต Backend รุ่นใหม่ก่อนบันทึกหรือส่งออก เพื่อให้รองรับเครื่องมือตัดต่อครบทุกค่า')
    if (current.current.saved && !current.current.dirty) return current.current.saved
    const draft = await saveEditorDraft(input, id)
    replace(draft, false)
    return draft
  }
  function discardAllowed() {
    return !current.current.dirty || window.confirm('มีการแก้ไขที่ยังไม่บันทึก ต้องการละทิ้งการแก้ไขนี้หรือไม่?')
  }
  function resetDraft() {
    resetHistory()
    current.current = { dirty: false, saved: null }
    localInput.current = emptyEditor()
    try { sessionStorage.removeItem(EDITOR_RECOVERY_KEY) } catch { /* Best effort. */ }
    setInput(localInput.current); setId(undefined); setDirty(false); setError('')
  }
  function newDraft() {
    if (discardAllowed()) resetDraft()
  }
  async function removeDraft() {
    if (!id || actionBusy.current) return
    const saved = current.current.saved
    const revision = saved?.revision ?? input.revision
    if (!revision) { toast.error('กรุณาเปิดร่างที่บันทึกไว้ก่อนลบ'); return }
    const title = saved?.title ?? input.title
    const unsaved = current.current.dirty ? '\nการแก้ไขที่ยังไม่บันทึกของร่างนี้จะถูกลบด้วย' : ''
    if (!window.confirm(`ลบร่าง EP “${title}” หรือไม่?${unsaved}\nลบเฉพาะร่างงาน คลิปต้นฉบับและไฟล์ที่ส่งออกจะยังอยู่`)) return
    const draftId = id
    await perform(async () => {
      await deleteEditorDraft(draftId, revision)
      setDrafts(all => all.filter(draft => draft.id !== draftId))
      if (current.current.id === draftId) resetDraft()
      toast.success(`ลบร่าง “${title}” แล้ว`)
    })
  }
  async function submit(kind: EditorJob['kind']) {
    await perform(async () => {
      const draft = await save()
      const job = await submitEditorJob(draft.id, kind)
      setJobs(previous => [job, ...previous.filter(j => j.id !== job.id)])
      toast.success(kind === 'transcribe' ? 'เพิ่มงานสร้างซับในคิวแล้ว' : 'เพิ่มงานส่งออกในคิวแล้ว')
    })
  }
  const active = jobs.some(j => j.draft_id === id && (j.status === 'queued' || j.status === 'running'))

  return <div className="flex min-w-0 flex-col gap-5">
    <EditorWorkspace input={input} id={id} dirty={dirty} drafts={drafts} caps={caps} shots={shots} projects={projects}
      busy={busy} loading={loading} error={error} libraryError={libraryError} active={active}
      onUpdate={update} onSave={() => void perform(async () => { await save(); toast.success('บันทึกร่างแล้ว') })}
      onNew={newDraft} onDeleteDraft={() => void removeDraft()} onLoad={nextId => {
        if (!nextId) { newDraft(); return }
        if (discardAllowed()) void perform(async () => replace(await editorDraft(nextId)))
      }} onCopy={() => void perform(async () => { const draft = await save(); replace(await duplicateEditorDraft(draft.id)); toast.success('ทำสำเนาร่างแล้ว') })}
      onRefresh={() => { setLoading(true); void loadLibrary() }} onSubmit={kind => void submit(kind)}
      onUndo={() => restoreHistory('undo')} onRedo={() => restoreHistory('redo')} canUndo={historyState.canUndo} canRedo={historyState.canRedo}
      onPerform={fn => void perform(fn)} onCaps={setCaps} />
    <EditorJobs jobs={jobs} error={queueError} onRefresh={refreshJobs} />
  </div>
}
