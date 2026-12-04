'use client'

import { useEffect, useState } from 'react'
import { editorWaveform, type EditorShot, type EditorWaveform } from '@/lib/editor'
import { waveformSamples } from '@/lib/editor-finishing'
import styles from './editor-workspace.module.css'

const cache=new Map<string,Promise<EditorWaveform>>()
const queue:(()=>void)[]=[]
let active=0
function load(path:string){
  let pending=cache.get(path)
  if(!pending){
    pending=new Promise<EditorWaveform>((resolve,reject)=>{
      const start=()=>{active++;void editorWaveform(path).then(resolve,reject).finally(()=>{active--;queue.shift()?.()})}
      if(active<3)start();else queue.push(start)
    })
    cache.set(path,pending)
    void pending.catch(()=>cache.delete(path))
    if(cache.size>256)cache.delete(cache.keys().next().value!)
  }
  return pending
}

export function EditorWaveformView({path,clip,length,loop=false}:{path:string;clip:Partial<EditorShot>;length:number;loop?:boolean}){
  const [result,setResult]=useState<{path:string;wave?:EditorWaveform;failed?:boolean}>({path:''})
  useEffect(()=>{let live=true;void load(path).then(wave=>{if(live)setResult({path,wave})}).catch(()=>{if(live)setResult({path,failed:true})});return()=>{live=false}},[path])
  if(result.path!==path||!result.wave)return <span className={styles.waveformMessage} aria-hidden="true">{result.failed?'คลื่นเสียงไม่พร้อม':'กำลังอ่านเสียง…'}</span>
  const peaks=waveformSamples(result.wave,clip,length,loop)
  if(!result.wave.has_audio)return <span className={styles.waveformMessage}>ไม่มีเสียง</span>
  const d=peaks.map((peak,i)=>`M${i} ${16-peak*15}v${Math.max(.2,peak*30)}`).join(' ')
  return <svg className={styles.waveform} style={clip.muted?{opacity:.15}:undefined} viewBox={`0 0 ${peaks.length} 32`} preserveAspectRatio="none" role="img" aria-label="รูปคลื่นเสียง"><path d={d} stroke="currentColor" strokeWidth=".8"/></svg>
}
