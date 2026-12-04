import type { EditorDraft, EditorInput, EditorShot, EditorSubtitle } from './editor'
import { clipStart, clipEnd, clipSpeed, timelineDuration, timelineSignature } from './editor-timeline'

export function trimClipEdge(shot: EditorShot, edge: 'start'|'end', delta: number, sourceDuration: number, fps: number): EditorShot {
  const speed=clipSpeed(shot), minimum=Math.max(.04,1/fps)*speed
  const start=clipStart(shot),end=clipEnd(shot,sourceDuration)
  const snapped=Math.round(delta*fps)/fps*speed
  return edge==='start'
    ? {...shot,trim_start:Math.max(0,Math.min(end-minimum,start+snapped))}
    : {...shot,trim_end:Math.min(sourceDuration,Math.max(start+minimum,end+snapped))}
}

export class EditorHistory<T> {
  past:T[]=[]
  future:T[]=[]
  gesture:{before:T;changed:boolean}|null=null
  begin(before:T){if(!this.gesture)this.gesture={before,changed:false}}
  record(before:T){
    if(this.gesture){this.gesture.changed=true;return}
    this.past.push(before);if(this.past.length>100)this.past.shift();this.future=[]
  }
  end(cancel:boolean):T|undefined{
    const gesture=this.gesture;this.gesture=null
    if(!gesture?.changed)return
    if(cancel)return gesture.before
    this.record(gesture.before)
  }
}

/** A slow save must update the revision without replacing newer local edits. */
export function rebaseEditorSave(snapshot:EditorInput,local:EditorInput,saved:EditorDraft):EditorInput{
  return local===snapshot?saved:{...local,revision:saved.revision}
}

export function retimeEditorSubtitles(previous:EditorInput,next:EditorInput,durations:Record<string,number>):EditorInput{
  if(timelineSignature(previous.shots)===timelineSignature(next.shots)&&previous.language===next.language&&(previous.fps??30)===(next.fps??30))return next
  if(!previous.subtitles.length)return {...next,subtitle_key:null,burn_subtitles:false}
  const backup=previous.subtitle_backup??(previous.subtitle_duration?{
    subtitles:previous.subtitles,duration:previous.subtitle_duration,key:previous.subtitle_key,
  }:null)
  const stale={...next,subtitles:previous.subtitles,subtitle_duration:previous.subtitle_duration,
    subtitle_key:null,burn_subtitles:false,subtitle_backup:backup}
  if(!previous.subtitle_key||!backup||previous.language!==next.language)return stale
  function intervals(input:EditorInput){
    let cursor=0
    return input.shots.map(shot=>{
      const source=shot.trim_end??durations[shot.path]
      if(!Number.isFinite(source)||source<=clipStart(shot))throw new Error('Unknown duration')
      const duration=timelineDuration(shot,source,input.fps??30)
      const interval={shot,start:cursor,end:cursor+duration,sourceEnd:source}
      cursor+=duration;return interval
    })
  }
  try{
    const old=intervals(previous),current=intervals(next)
    const total=current.at(-1)?.end??0
    if(!total||total>14400)return stale
    const subtitles:EditorSubtitle[]=[]
    for(const dest of current){
      const candidates=old.filter(src=>src.shot.path===dest.shot.path&&Math.min(src.sourceEnd,dest.sourceEnd)>Math.max(clipStart(src.shot),clipStart(dest.shot)))
      // Repeated source intervals have ambiguous caption identity. Preserve instead.
      for(let i=0;i<candidates.length;i++)for(let j=i+1;j<candidates.length;j++){
        if(Math.min(candidates[i].sourceEnd,candidates[j].sourceEnd)>Math.max(clipStart(candidates[i].shot),clipStart(candidates[j].shot)))return stale
      }
      for(const src of candidates)for(const cue of previous.subtitles){
        const from=Math.max(cue.start,src.start),to=Math.min(cue.end,src.end)
        if(to<=from)continue
        const sourceFrom=clipStart(src.shot)+(from-src.start)*clipSpeed(src.shot)
        const sourceTo=Math.min(src.sourceEnd,clipStart(src.shot)+(to-src.start)*clipSpeed(src.shot))
        const cutFrom=Math.max(sourceFrom,clipStart(dest.shot)),cutTo=Math.min(sourceTo,dest.sourceEnd)
        if(cutTo<=cutFrom)continue
        subtitles.push({text:cue.text,start:dest.start+(cutFrom-clipStart(dest.shot))/clipSpeed(dest.shot),
          end:Math.min(dest.end,dest.start+(cutTo-clipStart(dest.shot))/clipSpeed(dest.shot))})
      }
    }
    if(subtitles.length>10000)return stale
    subtitles.sort((a,b)=>a.start-b.start)
    for(let i=1;i<subtitles.length;i++)if(subtitles[i].start<subtitles[i-1].end){
      if(subtitles[i-1].end-subtitles[i].start>1e-6)return stale
      subtitles[i].start=subtitles[i-1].end
    }
    return {...next,subtitles,subtitle_duration:total,subtitle_key:'retimed-v1',subtitle_backup:backup}
  }catch{return stale}
}

export function subtitleSrt(cues:EditorSubtitle[]){
  const stamp=(seconds:number)=>{const ms=Math.round(seconds*1000);return `${String(Math.floor(ms/3600000)).padStart(2,'0')}:${String(Math.floor(ms/60000)%60).padStart(2,'0')}:${String(Math.floor(ms/1000)%60).padStart(2,'0')},${String(ms%1000).padStart(3,'0')}`}
  return cues.map((cue,i)=>`${i+1}\n${stamp(cue.start)} --> ${stamp(cue.end)}\n${cue.text}\n`).join('\n')
}
