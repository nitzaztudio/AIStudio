import { BACKEND_URL } from '@/lib/backend'
export const EDITOR_TOOLS_VERSION = 6

export interface EditorCrop { x: number; y: number; width: number; height: number }
export interface EditorColorGrade { brightness: number; contrast: number; saturation: number; temperature: number }
export interface EditorShot {
  path: string; label: string; volume: number
  muted?: boolean
  trim_start?: number; trim_end?: number | null; speed?: number; fade_in?: number; fade_out?: number
  crop?: EditorCrop
  color?: EditorColorGrade
}
export interface EditorMusic extends Omit<EditorShot, 'crop'|'color'> { start: number; loop: boolean }
export interface EditorSubtitle { start: number; end: number; text: string }
export interface EditorSubtitleBackup { subtitles: EditorSubtitle[]; duration: number; key: string | null }
export interface EditorLayerBase {
  id: string; label: string; start: number; end: number; enabled: boolean; opacity: number; x: number; y: number
}
export interface EditorVideoLayer extends EditorLayerBase, EditorShot { kind: 'video'; width: number; height: number }
export interface EditorTextLayer extends EditorLayerBase {
  kind: 'text'; text: string; font: 'thai'|'sans'; font_size: number; color: string
  outline_color: string; outline_width: number; background: string; background_opacity: number; bold: boolean
}
export type EditorLayer = EditorVideoLayer | EditorTextLayer
export interface EditorInput {
  revision?: number
  title: string
  project_id: string | null
  shots: EditorShot[]
  master_volume: number
  normalize_audio: boolean
  language: 'th' | 'auto'
  subtitles: EditorSubtitle[]
  subtitle_key: string | null
  subtitle_duration: number | null
  subtitle_backup?: EditorSubtitleBackup | null
  burn_subtitles: boolean
  end_card: { image: string; duration: number } | null
  music?: EditorMusic[]
  layers?: EditorLayer[]
  aspect_ratio?: 'original' | '16:9' | '9:16' | '1:1'
  fps?: 24 | 25 | 30 | 60
  output_resolution?: 'original' | '720p' | '1080p'
}
export interface EditorDraft extends EditorInput { id: string; revision: number; created_at: string; updated_at: string }
export interface EditorJob {
  id: string
  draft_id: string
  revision: number
  kind: 'transcribe' | 'export'
  status: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled'
  stage: string
  snapshot: EditorDraft
  cancel_requested: boolean
  history_synced?: boolean
  files_available?: boolean
  created_at: string
  updated_at: string
  error: string | null
  result: {
    video_path?: string
    thumbnail_path?: string
    subtitle_path?: string | null
    duration: number
    width?: number
    height?: number
    segments?: EditorSubtitle[]
    applied?: boolean
  } | null
}
export interface EditorCapabilities {
  tools_version?: number
  layers_ready?: boolean; layer_fonts?: {key: 'thai'|'sans'; family: string; line_height: number}[]
  render_ready: boolean; transcribe_ready: boolean; burn_ready: boolean
  model: string; model_cached: boolean; font_family: string; issues: string[]; max_shots: number
}
export interface EditorLibraryShot {
  id: string; prompt: string; status: string; videoPath: string | null
  thumbnailPath: string | null; projectId: string | null; duration: number | null
}
export interface EditorProject { id: string; name: string }
export interface EditorImportedMedia {path:string;label:string;duration:number;width:number;height:number;thumbnail_path:string;has_audio:boolean}
export interface EditorWaveform {duration:number;peaks:number[];has_audio:boolean}
export interface EditorPreflight {ok:boolean;errors:string[];warnings:string[]}

export const emptyEditor = (): EditorInput => ({
  title: 'EP 1', project_id: null, shots: [], master_volume: 1, normalize_audio: true,
  language: 'th', subtitles: [], subtitle_key: null, subtitle_duration: null,
  burn_subtitles: false, end_card: null,
  music: [], layers: [], aspect_ratio: 'original', fps: 30,
})

async function request<T>(path: string, init?: RequestInit, timeout = 45000): Promise<T> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeout)
  try {
    const response = await fetch(`${BACKEND_URL}/api/editor${path}`, { ...init, cache: 'no-store', signal: init?.signal ? AbortSignal.any([controller.signal,init.signal]) : controller.signal })
    if (!response.ok) {
      const body = await response.json().catch(() => null)
      const detail = body?.detail
      throw new Error(typeof detail === 'string' ? detail : Array.isArray(detail)
        ? detail.map((item: { msg: string }) => item.msg).join('; ')
        : `เรียก Auto Video Editor ไม่สำเร็จ (${response.status})`)
    }
    return response.json() as Promise<T>
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new Error('บริการตอบกลับช้า กรุณาตรวจรายการงานก่อนส่งซ้ำ')
    }
    throw error
  } finally { clearTimeout(timer) }
}
const json = (method: string, body?: unknown): RequestInit => ({
  method, headers: { 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body),
})
export const editorStatus = () => request<EditorCapabilities>('/status')
export const editorDrafts = () => request<EditorDraft[]>('/drafts')
export const editorImportedMedia = () => request<EditorImportedMedia[]>('/media')
export const importedMediaShot = (media:EditorImportedMedia):EditorLibraryShot => ({id:`import-${media.path}`,prompt:media.label,status:'DONE',videoPath:media.path,thumbnailPath:media.thumbnail_path,projectId:null,duration:media.duration})
export async function importEditorMedia(file:File,imageSeconds=5){const form=new FormData();form.append('file',file);form.append('image_seconds',String(imageSeconds));return request<EditorImportedMedia>('/media',{method:'POST',body:form},720000)}
export const editorWaveform = (path:string,signal?:AbortSignal)=>request<EditorWaveform>(`/waveform?path=${encodeURIComponent(path)}`,{signal},240000)
export const editorPreflight = (draft:EditorInput)=>request<EditorPreflight>('/preflight',json('POST',draft),180000)
export const editorDraft = (id: string) => request<EditorDraft>(`/drafts/${id}`)
export const saveEditorDraft = (input: EditorInput, id?: string) =>
  request<EditorDraft>(id ? `/drafts/${id}` : '/drafts', json(id ? 'PUT' : 'POST', input))
export const duplicateEditorDraft = (id: string) => request<EditorDraft>(`/drafts/${id}/duplicate`, json('POST'))
export const deleteEditorDraft = (id: string, revision: number) =>
  request<{id: string; deleted: boolean}>(`/drafts/${id}?revision=${revision}`, json('DELETE'))
export const editorJobs = () => request<EditorJob[]>('/jobs')
export const submitEditorJob = (draft_id: string, kind: EditorJob['kind']) => request<EditorJob>('/jobs', json('POST', { draft_id, kind }))
export const cancelEditorJob = (id: string) => request<EditorJob>(`/jobs/${id}/cancel`, json('POST'))
export const retryEditorJob = (id: string) => request<EditorJob>(`/jobs/${id}/retry`, json('POST'))
export const uploadEditorCard = (file: File) => {
  const form = new FormData(); form.append('file', file)
  return request<{ image: string }>('/end-cards', { method: 'POST', body: form })
}
export const editorCardUrl = (image: string) => `${BACKEND_URL}/api/editor/end-cards/${encodeURIComponent(image)}`
export const editorAudioUrl = (path: string) => path.startsWith('editor/audio/')
  ? `${BACKEND_URL}/api/editor/audio/${encodeURIComponent(path.split('/').pop()!)}` : `${BACKEND_URL}/api/media/${path}`
export const uploadEditorAudio = (file: File) => {
  const form = new FormData(); form.append('file', file)
  return request<{ path: string; label: string; duration: number }>('/audio', { method: 'POST', body: form }, 660000)
}
export const extractEditorAudio = (path: string) => request<{path: string; label: string; duration: number}>(
  '/audio/extract', json('POST', {path}), 660000,
)
export const editorSrtUrl = (id: string) => `${BACKEND_URL}/api/editor/drafts/${id}/subtitles`
export const editorDownloadUrl = (id: string, kind: 'video' | 'subtitles') => `${BACKEND_URL}/api/editor/jobs/${id}/download/${kind}`

export async function syncEditorHistory(job: EditorJob) {
  if (!job.result?.video_path) return
  const response = await fetch('/api/history', json('POST', {
    id: `editor-${job.id}`, project_id: job.snapshot.project_id, prompt: job.snapshot.title,
    type: 'MERGE', resolution: `${job.result.width}x${job.result.height}`, steps: 0, seed: -1,
    status: 'DONE', progress: 100, message: 'Auto Video Editor',
    created_at: job.created_at, updated_at: job.updated_at,
    video_path: job.result.video_path, thumbnail_path: job.result.thumbnail_path,
    duration: job.result.duration, output_filename: job.result.video_path.split('/').pop(),
  }))
  if (!response.ok) throw new Error('ส่งออกสำเร็จ แต่บันทึกประวัติไม่สำเร็จ กดลองบันทึกอีกครั้ง')
  await request(`/jobs/${job.id}/history-synced`, json('POST'))
}
