export interface PlaybackClip {
  start: number
  duration: number
  sourceStart: number
  sourceEnd: number
  speed: number
}
interface PlaybackMedia {
  currentTime: number
  readyState: number
  seeking: boolean
  paused: boolean
  ended: boolean
}
export interface PlaybackStamp { clip: string; revision: number; path: string; sourceStart: number; sourceEnd: number }

export const playbackPadding = (clip: PlaybackClip) => Math.max(0,clip.duration-(clip.sourceEnd-clip.sourceStart)/clip.speed)

/** The decoder owns time. Buffering or a seek must never advance the timeline. */
export function playbackPosition(clip: PlaybackClip, media: PlaybackMedia): number | null {
  if (media.ended || media.currentTime >= clip.sourceEnd - .001) return clip.start + clip.duration - playbackPadding(clip)
  if (media.readyState < 2 || media.seeking || media.paused) return null
  return Math.max(clip.start,Math.min(clip.start+clip.duration,clip.start+(media.currentTime-clip.sourceStart)/clip.speed))
}

export function needsPlaybackSeek(previous: PlaybackStamp | null, next: PlaybackStamp, currentTime: number, target: number) {
  if (!previous || previous.revision !== next.revision) return Math.abs(currentTime-target) > .001
  // Adjacent pieces of the same source can continue through a cut without restarting the decoder.
  if (previous.clip !== next.clip) {
    const contiguous = previous.path === next.path && Math.abs(previous.sourceEnd-next.sourceStart)<.001
    if(contiguous && currentTime>=next.sourceStart-.001 && currentTime<=next.sourceEnd) return false
    return Math.abs(currentTime-target) > .001
  }
  return false
}
