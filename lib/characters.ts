import { BACKEND_URL } from '@/lib/backend'

export interface CharacterSelection { id: string; outfit: string }
export interface ProjectCharacter {
  id: string
  project_id: string
  name: string
  appearance: string
  outfits: { name: string; description: string }[]
  voice_id: string | null
  images: string[]
  image_count: number
  created_at: string
  updated_at: string
}

export async function characterRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BACKEND_URL}/api/characters/${path}`, {
    ...init, cache: 'no-store', signal: init?.signal ?? AbortSignal.timeout(120000),
  })
  if (!response.ok) {
    const data = await response.json().catch(() => null)
    throw new Error(typeof data?.detail === 'string' ? data.detail : `จัดการตัวละครไม่สำเร็จ (${response.status})`)
  }
  return response.status === 204 ? undefined as T : response.json() as Promise<T>
}
export const listCharacters = (projectId: string, signal?: AbortSignal) => characterRequest<ProjectCharacter[]>(encodeURIComponent(projectId), {signal})
export const saveCharacter = (projectId: string, data: FormData, id?: string) => characterRequest<ProjectCharacter>(
  `${encodeURIComponent(projectId)}${id ? `/${encodeURIComponent(id)}` : ''}`, { method: id ? 'PUT' : 'POST', body: data })
export const deleteCharacter = (projectId: string, id: string) => characterRequest<void>(`${encodeURIComponent(projectId)}/${encodeURIComponent(id)}`, { method: 'DELETE' })
export const characterImageUrl = (character: ProjectCharacter, index = 0) =>
  `${BACKEND_URL}/api/characters/${encodeURIComponent(character.project_id)}/${encodeURIComponent(character.id)}/images/${index}?v=${encodeURIComponent(character.updated_at)}`
