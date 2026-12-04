import { BACKEND_URL } from '@/lib/backend'

export const PRODUCTION_STAGES = [
  { id: 'score', title: 'แกะทำนอง', model: 'SheetSage2', description: 'นำเสียงต้นฉบับเข้า workflow เพื่อสร้างโน้ตหรือ ABC' },
  { id: 'music', title: 'สร้างเพลง', model: 'YuE2', description: 'ใส่เนื้อร้องไทย/อังกฤษและทำนองที่เตรียมไว้' },
  { id: 'storyboard', title: 'สตอรี่บอร์ด', model: 'Qwen-Image 2.1', description: 'สร้างภาพแต่ละช็อตตาม Story และเวลาเพลง' },
  { id: 'character', title: 'หน้าตัวละคร', model: 'Qwen-Image 2.1', description: 'สร้างภาพอ้างอิง แล้วนำไปเพิ่มในตัวละครของโปรเจกต์' },
  { id: 'video', title: 'สร้างวิดีโอ', model: 'MiniMax H3', description: 'นำภาพอ้างอิงและ prompt เข้า workflow รุ่นที่ติดตั้งจริง' },
] as const

export type ProductionStage = typeof PRODUCTION_STAGES[number]['id']
export type Graph = Record<string, { class_type: string; inputs: Record<string, unknown>; _meta?: { title?: string } }>
export interface WorkflowProfile { id: string; name: string; stage: ProductionStage; workflow: Graph; created_at: string }
export interface ProductionAsset { index: number; filename: string; path: string }
export interface ProductionJob {
  id: string; profile_id: string; name: string; stage: ProductionStage; label: string
  status: 'uncertain' | 'queued' | 'collecting' | 'completed' | 'failed'
  prompt_id: string | null; error: string | null; warnings?: string[]; created_at: string; assets: ProductionAsset[]
}
export interface Preflight { ready: boolean; errors: string[]; node_count: number; note: string }
export interface Capabilities {
  stages: Record<ProductionStage, { name: string; installed: boolean }[]>
  models: Record<string, string[]>
  note: string
}
export interface ProductionRun { profile_id: string; request_id: string; label: string }

export class ProductionApiError extends Error {
  constructor(message: string, public status: number) { super(message); this.name = 'ProductionApiError' }
}

export async function productionApi<T>(path: string, body?: unknown): Promise<T> {
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), 180000)
  try {
    const response = await fetch(`${BACKEND_URL}/api/production${path}`, {
      method: body === undefined ? 'GET' : 'POST',
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
      cache: 'no-store', signal: controller.signal,
    })
    if (!response.ok) {
      const data = await response.json().catch(() => null)
      const detail = data?.detail
      throw new ProductionApiError(typeof detail === 'string' ? detail : Array.isArray(detail) ? detail.map((row: { msg: string }) => row.msg).join(', ') : `HTTP ${response.status}`, response.status)
    }
    return response.json() as Promise<T>
  } finally { clearTimeout(timeout) }
}

export function productionUrl(path: string) { return `${BACKEND_URL}/api/production${path}` }

export function parseProductionGraph(text: string): Graph {
  const parsed = JSON.parse(text)
  if (!parsed || Array.isArray(parsed) || typeof parsed !== 'object' || !Object.keys(parsed).length
    || Object.values(parsed).some((node) => !node || typeof node !== 'object' || !('class_type' in node) || !('inputs' in node))) {
    throw new Error('เลือกไฟล์ Export แบบ API JSON จาก ComfyUI ไม่ใช่ไฟล์ canvas')
  }
  return parsed as Graph
}

export const JOB_LABELS: Record<ProductionJob['status'], string> = {
  uncertain: 'ต้องตรวจคิว ComfyUI', queued: 'ส่งแล้ว / รอผล', collecting: 'กำลังเก็บผลลัพธ์', completed: 'เสร็จแล้ว', failed: 'ไม่สำเร็จ',
}
