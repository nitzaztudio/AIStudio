'use client'
/* eslint-disable @next/next/no-img-element */

import { useEffect, useRef, useState, type FormEvent } from 'react'
import Link from 'next/link'
import { Loader2, Plus, Users } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { characterImageUrl, deleteCharacter, listCharacters, saveCharacter, type ProjectCharacter } from '@/lib/characters'
import { fetchSpeechVoices, type SpeechVoice } from '@/lib/speech'

export function CharacterLibrary({ projectId }: {projectId:string}) {
  const [characters,setCharacters] = useState<ProjectCharacter[]>([])
  const [voices,setVoices] = useState<SpeechVoice[]>([])
  const [editing,setEditing] = useState<ProjectCharacter | null>(null)
  const [confirm,setConfirm] = useState('')
  const [loading,setLoading] = useState(true)
  const [saving,setSaving] = useState(false)
  const [deleting,setDeleting] = useState('')
  const [error,setError] = useState('')
  const [voiceError,setVoiceError] = useState('')
  const busy = useRef(false)
  const formRef = useRef<HTMLFormElement>(null)
  useEffect(() => {
    const controller=new AbortController()
    listCharacters(projectId,controller.signal).then(data=>{
      if (!controller.signal.aborted) {setCharacters(data);setError('')}
    }).catch(error=>{
      if (!controller.signal.aborted) setError(error instanceof Error ? error.message : 'โหลดตัวละครไม่สำเร็จ')
    }).finally(()=>{if (!controller.signal.aborted) setLoading(false)})
    fetchSpeechVoices().then(data => {if (!controller.signal.aborted) setVoices(data)}).catch(() => {if (!controller.signal.aborted) setVoiceError('โหลดคลังเสียงไม่ได้ สามารถบันทึกตัวละครโดยไม่ผูกเสียงได้')})
    return () => controller.abort()
  },[projectId])

  async function save(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy.current) return
    const form=event.currentTarget
    const data=new FormData(form)
    const lines=String(data.get('outfit_lines') ?? '').split('\n').map(line=>line.trim()).filter(Boolean)
    const outfits=[]
    for (const line of lines) {
      const separator=line.indexOf('|')
      if(separator < 1 || !line.slice(separator+1).trim()) {setError('แต่ละบรรทัดชุดใช้รูปแบบ ชื่อชุด | รายละเอียด');return}
      outfits.push({name:line.slice(0,separator).trim(),description:line.slice(separator+1).trim()})
    }
    const files=data.getAll('files').filter((file):file is File => file instanceof File && file.size>0)
    if ((!editing && files.length===0) || files.length>3 || files.some(file=>file.size>10*1024*1024)) {setError('กรุณาแนบรูป 1–3 รูป แต่ละรูปไม่เกิน 10 MB');return}
    data.delete('files'); files.forEach(file=>data.append('files',file))
    data.delete('outfit_lines');data.set('outfits',JSON.stringify(outfits))
    busy.current=true;setSaving(true);setError('')
    try {
      const saved=await saveCharacter(projectId,data,editing?.id)
      setCharacters(current=>[...current.filter(item=>item.id!==saved.id),saved])
      setEditing(null);form.reset();toast.success('บันทึกตัวละครแล้ว เลือกใช้ซ้ำในแต่ละช็อตได้เลย')
    }catch(error){setError(error instanceof Error ? error.message : 'บันทึกไม่สำเร็จ')}
    finally{busy.current=false;setSaving(false)}
  }
  async function remove(character:ProjectCharacter) {
    if(busy.current)return
    busy.current=true;setDeleting(character.id);setError('')
    try{await deleteCharacter(projectId,character.id);setCharacters(current=>current.filter(item=>item.id!==character.id));if(editing?.id===character.id)setEditing(null);setConfirm('');toast.success('ลบตัวละครแล้ว วิดีโอที่สร้างไว้ยังอยู่')}
    catch(error){setError(error instanceof Error ? error.message : 'ลบไม่สำเร็จ')}
    finally{busy.current=false;setDeleting('')}
  }
  return <Card>
    <CardHeader>
      <CardTitle className="flex items-center gap-2"><Users className="size-5" />คลังตัวละครประจำโปรเจกต์</CardTitle>
      <CardDescription>บันทึกรูปและลักษณะครั้งเดียว แล้วเลือกตัวละครและชุดในแต่ละช็อต ระบบแนบข้อมูลให้เอง</CardDescription>
      <div className="mt-2 flex flex-wrap gap-3 text-sm text-primary">
        <Link className="underline underline-offset-2" href={`/studio?project=${encodeURIComponent(projectId)}`}>สร้างคลิปด้วยตัวละครนี้</Link>
        <Link className="underline underline-offset-2" href={`/shortfilm?project=${encodeURIComponent(projectId)}`}>สร้างหนังสั้นในโปรเจกต์นี้</Link>
      </div>
    </CardHeader>
    <CardContent className="flex flex-col gap-5">
      {loading && <p className="text-sm text-muted-foreground">กำลังโหลดตัวละคร…</p>}
      {!loading && !characters.length && <p className="rounded-lg border border-dashed border-border p-4 text-sm text-muted-foreground">ยังไม่มีตัวละคร เพิ่มรูปใบหน้าและรูปเต็มตัว พร้อมลักษณะประจำตัวได้ด้านล่าง</p>}
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {characters.map(character=><div key={character.id} className="flex min-w-0 flex-col gap-3 rounded-xl border border-border p-3">
          <div className="flex gap-2 overflow-x-auto">{character.images.map((image,index)=><img key={image} loading="lazy" className="size-24 rounded-lg object-cover" src={characterImageUrl(character,index)} alt={`${character.name} รูป ${index+1}`} />)}</div>
          <h3 className="break-words font-semibold">{character.name}</h3>
          <p className="whitespace-pre-wrap break-words text-xs text-muted-foreground">{character.appearance}</p>
          <p className="text-xs text-muted-foreground">{character.outfits.length} ชุด{character.voice_id ? ' · มีเสียงประจำตัว' : ''}</p>
          <div className="flex flex-wrap gap-2">
            <Button type="button" variant="outline" size="sm" disabled={saving || Boolean(deleting)} onClick={()=>{setEditing(character);setError('');window.setTimeout(()=>formRef.current?.scrollIntoView({behavior:'smooth',block:'center'}),0)}}>แก้ไข {character.name}</Button>
            <Button type="button" variant="ghost" size="sm" disabled={saving || Boolean(deleting)} onClick={()=>setConfirm(character.id)}>ลบ {character.name}</Button>
          </div>
          {confirm===character.id && <div className="flex flex-wrap items-center gap-2 text-xs"><span>ลบตัวละครนี้?</span><Button type="button" size="sm" variant="destructive" disabled={Boolean(deleting)} onClick={()=>void remove(character)}>ยืนยันลบตัวละคร</Button><Button type="button" size="sm" variant="outline" disabled={Boolean(deleting)} onClick={()=>setConfirm('')}>ยกเลิก</Button></div>}
        </div>)}
      </div>
      <form key={editing?.id ?? 'new'} ref={formRef} onSubmit={save} className="flex flex-col gap-4 rounded-xl border border-border bg-muted/20 p-4">
        <h3 className="font-semibold">{editing ? `แก้ไขตัวละคร ${editing.name}` : 'เพิ่มตัวละคร'}</h3>
        <div className="flex flex-col gap-2"><label htmlFor="character-name" className="text-sm">ชื่อตัวละคร</label><Input id="character-name" name="name" defaultValue={editing?.name ?? ''} maxLength={80} placeholder="เช่น อรวรรณ" required disabled={saving} /></div>
        <div className="flex flex-col gap-2"><label htmlFor="character-appearance" className="text-sm">ลักษณะประจำตัว</label><Textarea id="character-appearance" name="appearance" defaultValue={editing?.appearance ?? ''} rows={3} maxLength={4000} placeholder="ใบหน้า ทรงผม รูปร่าง บุคลิก และรายละเอียดที่ต้องคงเดิมทุกช็อต" required disabled={saving} /></div>
        <div className="flex flex-col gap-2"><label htmlFor="character-images" className="text-sm">รูปอ้างอิงตัวละคร</label><Input id="character-images" name="files" type="file" accept=".png,.jpg,.jpeg,.webp" multiple required={!editing} disabled={saving} /><p className="text-xs text-muted-foreground">1–3 รูป · PNG, JPEG, WebP · รูปละไม่เกิน 10 MB{editing ? ' · ไม่เลือกไฟล์ใหม่จะเก็บรูปเดิม เลือกใหม่จะแทนที่รูปทั้งหมด' : ' · แนะนำใบหน้าและเต็มตัว'}</p></div>
        <div className="flex flex-col gap-2"><label htmlFor="character-outfits" className="text-sm">ชุดที่บันทึกไว้ (ไม่บังคับ)</label><Textarea id="character-outfits" name="outfit_lines" defaultValue={editing?.outfits.map(outfit=>`${outfit.name} | ${outfit.description}`).join('\n') ?? ''} rows={3} placeholder={'ชุดทำงาน | เสื้อขาว กระโปรงดำ\nชุดลำลอง | เสื้อยืดฟ้า กางเกงยีนส์'} disabled={saving} /><p className="text-xs text-muted-foreground">หนึ่งชุดต่อบรรทัด สูงสุด 10 ชุด เลือกใช้แยกตามช็อตได้</p></div>
        <div className="flex flex-col gap-2"><label htmlFor="character-voice" className="text-sm">เสียงประจำตัว (ไม่บังคับ)</label><select id="character-voice" name="voice_id" defaultValue={editing?.voice_id ?? ''} disabled={saving} className="h-9 rounded-lg border border-input bg-background px-3 text-sm"><option value="">ไม่ผูกเสียงต้นแบบ</option>{editing?.voice_id && !voices.some(voice=>voice.id===editing.voice_id) && <option value={editing.voice_id}>เสียงเดิมไม่อยู่ในคลัง กรุณาเลือกใหม่</option>}{voices.map(voice=><option key={voice.id} value={voice.id}>{voice.name}</option>)}</select><p className="text-xs text-muted-foreground">แนบเป็นเสียงอ้างอิงใน REF2VA · <Link className="text-primary underline" href="/speech">เพิ่มเสียงต้นแบบในเมนูสร้างเสียงพูด</Link></p>{voiceError && <p className="text-xs text-muted-foreground">{voiceError}</p>}</div>
        {error && <p role="alert" className="break-words text-sm text-destructive">{error}</p>}
        <div className="flex flex-wrap gap-2"><Button type="submit" disabled={saving || Boolean(deleting)}>{saving ? <Loader2 className="size-4 animate-spin" /> : <Plus className="size-4" />}บันทึกตัวละคร</Button>{editing && <Button type="button" variant="outline" disabled={saving} onClick={()=>{setEditing(null);setError('')}}>ยกเลิกแก้ไข</Button>}</div>
      </form>
    </CardContent>
  </Card>
}
