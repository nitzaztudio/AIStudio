import type { EditorDraft, EditorInput, EditorJob } from './editor'
import { timelineSignature } from './editor-timeline'

export const EDITOR_RECOVERY_KEY = 'h3-editor-unsaved-v1'

/** Merge only a known transcription update; retain unrelated local form edits. */
export function mergeEditorTranscription(local: EditorInput, saved: EditorDraft | null, latest: EditorDraft, job: EditorJob): EditorInput | null {
  if (!saved || saved.id !== latest.id || latest.revision !== saved.revision + 1 || !job.result?.applied) return null
  if (JSON.stringify(local.subtitles) !== JSON.stringify(saved.subtitles)) return null
  const sameTimeline = local.language === latest.language && (local.fps ?? 30) === (latest.fps ?? 30) &&
    timelineSignature(local.shots) === timelineSignature(latest.shots)
  return { ...local, revision: latest.revision, ...(sameTimeline ? {
    subtitles: latest.subtitles, subtitle_key: latest.subtitle_key, subtitle_duration: latest.subtitle_duration,
    subtitle_backup: latest.subtitle_backup,
  } : {}) }
}
