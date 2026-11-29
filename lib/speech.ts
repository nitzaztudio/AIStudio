import { BACKEND_URL } from '@/lib/backend'

export interface SpeechStatus {
  voice_cloning_ready?: boolean
  ready: boolean
  connected: boolean
  models: string[]
  default_model?: string
  message: string
  missing_nodes: string[]
  max_text_length: number
}

export interface SpeechJob {
  id: string
  text: string
  model: string
  seed: number
  format: 'mp3' | 'flac'
  status: 'SUBMITTING' | 'PENDING' | 'RUNNING' | 'DONE' | 'FAILED'
  message: string
  created_at: string
  completed_at?: string
  audio_path: string | null
  error: string | null
  voice_id?: string | null
  voice_name?: string | null
  voice_gender?: VoiceGender | null
  connection_error?: string
}

export interface SpeechInput {
  text: string
  model: string
  seed: number
  format: 'mp3' | 'flac'
  voice_id?: string | null
}

export type VoiceGender = 'male' | 'female' | 'other'
export interface SpeechVoice {
  id: string
  name: string
  gender: VoiceGender
  reference_text: string
  duration: number
  created_at: string
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const controller = new AbortController()
  const timer = window.setTimeout(() => controller.abort(), 45000)
  try {
    const response = await fetch(`${BACKEND_URL}/api/speech${path}`, {
      ...init, signal: controller.signal, cache: 'no-store',
    })
    if (!response.ok) {
      const body = await response.json().catch(() => null)
      throw new Error(typeof body?.detail === 'string' ? body.detail : `เรียกบริการเสียงไม่สำเร็จ (${response.status})`)
    }
    if (response.status === 204) return undefined as T
    return response.json() as Promise<T>
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new Error('บริการเสียงตอบกลับช้า กรุณาตรวจประวัติงานก่อนลองสร้างอีกครั้ง')
    }
    throw error
  } finally {
    window.clearTimeout(timer)
  }
}

export const fetchSpeechStatus = () => request<SpeechStatus>('/status')
export const fetchSpeechJobs = () => request<SpeechJob[]>('/jobs')
export const createSpeech = (input: SpeechInput) => request<SpeechJob>('/jobs', {
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(input),
})
export const speechAudioUrl = (id: string, download = false) =>
  `${BACKEND_URL}/api/speech/jobs/${encodeURIComponent(id)}/audio${download ? '?download=true' : ''}`

export const fetchSpeechVoices = () => request<SpeechVoice[]>('/voices')
export const createSpeechVoice = (form: FormData) => request<SpeechVoice>('/voices', { method: 'POST', body: form })
export const deleteSpeechVoice = (id: string) => request<void>(`/voices/${encodeURIComponent(id)}`, { method: 'DELETE' })
export const speechVoiceAudioUrl = (id: string) => `${BACKEND_URL}/api/speech/voices/${encodeURIComponent(id)}/audio`
