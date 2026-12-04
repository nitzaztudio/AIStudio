'use client'

import { useEffect, useId, useRef, useState } from 'react'
import { BACKEND_URL, getMediaUrl } from '@/lib/backend'
import type { EditorLayer, EditorVideoLayer, EditorCapabilities } from '@/lib/editor'
import { layerEnd, positionLayer } from '@/lib/editor-layers'
import { clipStart, clipSpeed, fullCrop, fadeLevel } from '@/lib/editor-timeline'
import { colorMatrix, isNeutralColor } from '@/lib/editor-color'
import styles from './editor-workspace.module.css'

function LayerVideo({layer,time,total,playing,seekRevision,duration,width,height,master,onMetadata}: {
  layer:EditorVideoLayer;time:number;total:number;playing:boolean;seekRevision:number;duration:number;width:number;height:number;master:number
  onMetadata:(path:string,duration:number,width?:number,height?:number)=>void
}) {
  const ref=useRef<HTMLVideoElement>(null),prior=useRef({active:false,seek:-1})
  const [metadata,setMetadata]=useState({width:16,height:9,ready:false})
  const [failed,setFailed]=useState(false)
  const id=`overlay-color-${useId().replace(/:/g,'')}`
  const end=layerEnd(layer,duration,total),active=layer.enabled&&time>=layer.start&&time<end
  const local=Math.max(0,time-layer.start),crop=layer.crop??fullCrop
  useEffect(()=>{
    const video=ref.current;if(!video||!metadata.ready)return
    const target=clipStart(layer)+local*clipSpeed(layer)
    if(active&&(!prior.current.active||prior.current.seek!==seekRevision||Math.abs(video.currentTime-target)>(playing?.3:.001)))video.currentTime=Math.min(video.duration-.001,target)
    prior.current={active,seek:seekRevision}
    video.playbackRate=clipSpeed(layer);video.volume=layer.muted?0:Math.min(1,Math.max(0,layer.volume*master*fadeLevel(layer,local,end-layer.start)))
    if(active&&playing){if(video.paused)void video.play().catch(()=>{})}else video.pause()
  },[layer,active,local,end,playing,seekRevision,master,metadata.ready])
  const ratio=metadata.width/metadata.height*crop.width/crop.height
  const cw=Math.min(width,height*ratio),ch=cw/ratio
  return <>
    <svg width="0" height="0" aria-hidden="true" style={{position:'absolute'}}><defs><filter id={id} colorInterpolationFilters="sRGB"><feColorMatrix type="matrix" values={colorMatrix(layer.color).join(' ')}/></filter></defs></svg>
    <div style={{position:'absolute',left:(width-cw)/2,top:(height-ch)/2,width:cw,height:ch,overflow:'hidden',filter:`brightness(${fadeLevel(layer,local,end-layer.start)})`}}>
      <video ref={ref} src={getMediaUrl(layer.path)??undefined} aria-label={`วิดีโอซ้อน ${layer.label}`} playsInline preload="metadata"
        style={{position:'absolute',maxWidth:'none',width:`${100/crop.width}%`,height:`${100/crop.height}%`,left:`${-crop.x/crop.width*100}%`,top:`${-crop.y/crop.height*100}%`,objectFit:'fill',filter:isNeutralColor(layer.color)?'none':`url(#${id})`}}
        onLoadedMetadata={e=>{const v=e.currentTarget;setMetadata({width:v.videoWidth,height:v.videoHeight,ready:true});onMetadata(layer.path,v.duration,v.videoWidth,v.videoHeight)}} onError={()=>setFailed(true)}/>
    </div>{failed?<span role="alert">เปิดคลิปเลเยอร์ไม่ได้</span>:null}
  </>
}

export function EditorLayerPreview({layers,time,total,playing,seekRevision,width,height,master,durations,selectedId,onSelect,onChange,onMetadata,fonts,onGestureStart,onGestureEnd}: {
  onGestureStart:()=>void;onGestureEnd:(cancel?:boolean)=>void
  fonts?:EditorCapabilities['layer_fonts'];layers:EditorLayer[];time:number;total:number;playing:boolean;seekRevision:number;width:number;height:number;master:number
  durations:Record<string,{duration:number}>;selectedId?:string;onSelect:(id:string)=>void;onChange:(layer:EditorLayer)=>void
  onMetadata:(path:string,duration:number,width?:number,height?:number)=>void
}) {
  const drag=useRef<{layer:EditorLayer;x:number;y:number}|null>(null)
  return <>
    <style>{`@font-face{font-family:H3LayerThai;src:url('${BACKEND_URL}/api/editor/fonts/thai')}@font-face{font-family:H3LayerSans;src:url('${BACKEND_URL}/api/editor/fonts/sans')}`}</style>
    {layers.map(layer=>{
      const end=layerEnd(layer,layer.kind==='video'?(durations[layer.path]?.duration??5):0,total)
      const visible=layer.enabled&&time>=layer.start&&time<end
      const box=layer.kind==='video'?{width:layer.width*width,height:layer.height*height}:{maxWidth:'none'}
      return <div key={layer.id} className={`${styles.layerVisual} ${selectedId===layer.id?styles.layerVisualSelected:''}`}
        role="button" tabIndex={visible?0:-1} aria-label={`เลือกเลเยอร์บนภาพ ${layer.label||layer.kind}`}
        style={{...box,left:layer.x*width,top:layer.y*height,opacity:layer.opacity,visibility:visible?'visible':'hidden',background:layer.kind==='video'?'black':undefined}}
        onClick={e=>{e.stopPropagation();onSelect(layer.id)}} onKeyDown={e=>{if(e.key==='Enter')onSelect(layer.id)}}
        onPointerDown={e=>{onGestureStart();e.stopPropagation();e.currentTarget.setPointerCapture(e.pointerId);onSelect(layer.id);drag.current={layer,x:e.clientX,y:e.clientY}}}
        onPointerMove={e=>{const d=drag.current;if(!d||d.layer.id!==layer.id||!width||!height)return;onChange(positionLayer(d.layer,d.layer.x+(e.clientX-d.x)/width,d.layer.y+(e.clientY-d.y)/height))}}
        onPointerUp={()=>{drag.current=null;onGestureEnd()}} onPointerCancel={()=>{drag.current=null;onGestureEnd(true)}} onLostPointerCapture={()=>{if(drag.current){drag.current=null;onGestureEnd()}}}>
        {layer.kind==='video'?<LayerVideo layer={layer} time={time} total={total} playing={playing} seekRevision={seekRevision} duration={durations[layer.path]?.duration??5} width={layer.width*width} height={layer.height*height} master={master} onMetadata={onMetadata}/>:<div style={{fontFamily:layer.font==='thai'?'H3LayerThai':'H3LayerSans',fontSize:layer.font_size*height,fontWeight:layer.bold?700:400,lineHeight:fonts?.find(f=>f.key===layer.font)?.line_height??1.2,color:layer.color,WebkitTextStroke:`${layer.outline_width*height}px ${layer.outline_color}`,paintOrder:'stroke fill',whiteSpace:'pre',pointerEvents:'none'}}>
          {layer.text.split('\n').map((line,i)=><div key={i} style={{width:'max-content',minHeight:'1em',backgroundColor:`${layer.background}${Math.round(layer.background_opacity*255).toString(16).padStart(2,'0')}`}}>{line||'\u00a0'}</div>)}
        </div>}
      </div>
    })}
  </>
}
