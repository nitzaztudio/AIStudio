import type { EditorLayer, EditorTextLayer, EditorVideoLayer } from './editor'
import { clipDuration } from './editor-timeline'

export function newTextLayer(time: number, total: number): EditorTextLayer {
  const start=Math.max(0,Math.min(time,Math.max(0,total-.04)))
  return {id:crypto.randomUUID().replace(/-/g,''),kind:'text',label:'ข้อความ',start,end:Math.max(start+.04,Math.min(total,start+5)),
    enabled:true,opacity:1,x:.08,y:.1,text:'ข้อความใหม่',font:'thai',font_size:.06,color:'#ffffff',
    outline_color:'#000000',outline_width:.002,background:'#000000',background_opacity:0,bold:false}
}
export function newVideoLayer(path: string, label: string, time: number, total: number, duration: number): EditorVideoLayer {
  const base=newTextLayer(time,total)
  return {id:base.id,kind:'video',label:label.slice(0,300),path,start:base.start,end:Math.max(base.start+.04,Math.min(total,base.start+duration)),
    enabled:true,opacity:1,x:.6,y:.05,width:.35,height:.35,volume:0,trim_start:0,speed:1}
}
export function layerEnd(layer: EditorLayer, duration: number, total: number) {
  return Math.min(total,layer.end,layer.kind==='video'?layer.start+clipDuration(layer,duration):Infinity)
}
export function moveLayer(layer: EditorLayer, start: number): EditorLayer {
  const value=Math.max(0,Math.min(14400-(layer.end-layer.start),start))
  return {...layer,start:value,end:value+(layer.end-layer.start)}
}
export function positionLayer(layer: EditorLayer, x: number, y: number): EditorLayer {
  return {...layer,x:Math.max(0,Math.min(layer.kind==='video'?1-layer.width:.99,x)),
    y:Math.max(0,Math.min(layer.kind==='video'?1-layer.height:.99,y))}
}
