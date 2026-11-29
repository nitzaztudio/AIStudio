import type { EditorShot } from './editor'

export const fullCrop = { x: 0, y: 0, width: 1, height: 1 }
export const clipSpeed = (shot: EditorShot) => shot.speed ?? 1
export const clipStart = (shot: EditorShot) => shot.trim_start ?? 0
export const clipEnd = (shot: EditorShot, sourceDuration: number) => shot.trim_end ?? sourceDuration
export const clipDuration = (shot: EditorShot, sourceDuration: number) => Math.max(0, (clipEnd(shot, sourceDuration) - clipStart(shot)) / clipSpeed(shot))
export const timelineDuration = (shot: EditorShot, sourceDuration: number, fps: number) => Math.max(1/fps, Math.ceil(clipDuration(shot,sourceDuration)*fps-.001)/fps)
export function fadeLevel(clip: {fade_in?: number; fade_out?: number}, time: number, duration: number) {
  if (duration <= 0) return 0
  const incoming = clip.fade_in ? Math.min(1,Math.max(0,time)/Math.min(clip.fade_in,duration)) : 1
  const outgoing = clip.fade_out ? Math.min(1,Math.max(0,duration-time)/Math.min(clip.fade_out,duration)) : 1
  return incoming*outgoing
}

/** Split at output seconds relative to the clip, retaining source timing and outer fades. */
export function splitClip(shot: EditorShot, at: number, sourceDuration: number): EditorShot[] {
  const duration = clipDuration(shot, sourceDuration)
  if (at < .04 || duration - at < .04) return [shot]
  const boundary = clipStart(shot) + at * clipSpeed(shot)
  return [{ ...shot, trim_end: boundary, fade_out: 0 }, { ...shot, trim_start: boundary, fade_in: 0 }]
}

export function removeClipRange(shot: EditorShot, from: number, to: number, sourceDuration: number): EditorShot[] {
  const start = clipStart(shot), end = clipEnd(shot, sourceDuration)
  if (from < start || to > end || from >= to) return [shot]
  const clips: EditorShot[] = []
  if ((from - start) / clipSpeed(shot) >= .04) clips.push({ ...shot, trim_end: from, fade_out: 0 })
  if ((end - to) / clipSpeed(shot) >= .04) clips.push({ ...shot, trim_start: to, fade_in: 0 })
  return clips
}

export function timelineSignature(shots: EditorShot[]) {
  return JSON.stringify(shots.map(s => [s.path, clipStart(s), s.trim_end ?? null, clipSpeed(s)]))
}

export function formatTime(seconds: number) {
  const safe = Math.max(0, seconds || 0)
  return `${Math.floor(safe / 60).toString().padStart(2, '0')}:${(safe % 60).toFixed(1).padStart(4, '0')}`
}
