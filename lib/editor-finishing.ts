import type { EditorInput, EditorShot, EditorWaveform } from './editor'

export const EXPORT_PRESETS: {id:string;label:string;aspect_ratio:EditorInput['aspect_ratio'];output_resolution:NonNullable<EditorInput['output_resolution']>;fps:EditorInput['fps']}[]=[
  {id:'original',label:'ตามคลิปต้นฉบับ',aspect_ratio:'original',output_resolution:'original',fps:30},
  {id:'youtube',label:'YouTube · 1920 × 1080',aspect_ratio:'16:9',output_resolution:'1080p',fps:30},
  {id:'vertical',label:'แนวตั้ง · 1080 × 1920',aspect_ratio:'9:16',output_resolution:'1080p',fps:30},
  {id:'square',label:'จัตุรัส · 1080 × 1080',aspect_ratio:'1:1',output_resolution:'1080p',fps:30},
]
export function stepFrame(time:number,direction:number,fps:number,total:number){
  return Math.max(0,Math.min(total,(Math.round(time*fps)+direction)/fps))
}
export function fitTimelineZoom(width:number,total:number){return Math.max(.01,Math.min(240,Math.max(1,width-2)/(total+2)))}

/** Sample peaks in output time so trimming, playback speed and loops stay aligned. */
export function waveformSamples(wave:EditorWaveform,clip:Partial<EditorShot>,length:number,loop=false,count=180){
  if(!wave.has_audio||!wave.peaks.length||wave.duration<=0)return []
  const start=clip.trim_start??0,end=clip.trim_end??wave.duration,speed=clip.speed??1
  const sourceLength=end-start
  if(sourceLength<=0)return []
  return Array.from({length:count},(_,i)=>{
    const elapsed=i/count*length*speed
    if(!loop&&elapsed>=sourceLength)return 0
    const position=start+(loop?elapsed%sourceLength:elapsed)
    const index=Math.max(0,Math.min(wave.peaks.length-1,Math.floor(position/wave.duration*wave.peaks.length)))
    return wave.peaks[index]??0
  })
}
