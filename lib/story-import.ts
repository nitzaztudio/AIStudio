import { storyRequest, type StoryInput, type StoryPlan } from './story'

export const MAX_STORY_IMPORT_BYTES = 2_000_000
export interface StoryImportPreview {
  plan: StoryInput
  counts: { chapters: number; scenes: number; shots: number }
  warnings: string[]
}
export const storyImportTemplate = () => storyRequest<{ instructions: string }>('/import/template')
export const previewStoryImport = (content: string, projectId: string | null) =>
  storyRequest<StoryImportPreview>('/import/preview', 'POST', { content, project_id: projectId })
export const submitStoryImport = (content: string, projectId: string | null) =>
  storyRequest<StoryPlan>('/import', 'POST', { content, project_id: projectId })
