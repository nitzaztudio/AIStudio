'use client'
/* eslint-disable @next/next/no-img-element */

import { useEffect, useId, useState } from 'react'
import Link from 'next/link'
import { characterImageUrl, listCharacters, type CharacterSelection, type ProjectCharacter } from '@/lib/characters'

export function ProjectPicker({ value, onChange, label = 'โปรเจกต์' }: { value: string; onChange: (id: string) => void; label?: string }) {
  const id = useId()
  const [projects, setProjects] = useState<{id:string;name:string}[]>([])
  const [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    fetch('/api/projects', { cache:'no-store', signal:controller.signal }).then(async response => {
      if (!response.ok) throw new Error('โหลดโปรเจกต์ไม่สำเร็จ')
      const data = await response.json()
      if (!controller.signal.aborted) setProjects(data)
    }).catch(error => { if (!controller.signal.aborted) setError(error instanceof Error ? error.message : 'โหลดโปรเจกต์ไม่สำเร็จ') })
    return () => controller.abort()
  }, [])
  return <div className="flex flex-col gap-2">
    <label htmlFor={id} className="text-sm font-medium">{label}</label>
    <select id={id} value={value} onChange={event => onChange(event.target.value)} className="h-9 w-full rounded-lg border border-input bg-background px-3 text-sm">
      <option value="">ไม่ผูกโปรเจกต์</option>
      {value && !projects.some(project => project.id === value) && <option value={value}>โปรเจกต์ที่เลือก ({value})</option>}
      {projects.map(project => <option key={project.id} value={project.id}>{project.name}</option>)}
    </select>
    {error && <p role="alert" className="text-xs text-destructive">{error}</p>}
  </div>
}

export function CharacterPicker({ projectId, value, onChange, mode, label = 'ตัวละครในช็อตนี้' }: {
  projectId: string; value: CharacterSelection[]; onChange: (cast: CharacterSelection[]) => void; mode: string; label?: string
}) {
  const id = useId()
  const [data, setData] = useState<{projectId:string;characters:ProjectCharacter[]}>({projectId:'',characters:[]})
  const [failure, setFailure] = useState<{projectId:string;message:string} | null>(null)
  const characters = data.projectId === projectId ? data.characters : []
  useEffect(() => {
    if (!projectId) return
    const controller = new AbortController()
    listCharacters(projectId,controller.signal).then(characters => {
      if (!controller.signal.aborted) { setData({projectId,characters}); setFailure(null) }
    }).catch(error => {
      if (!controller.signal.aborted) setFailure({projectId,message:error instanceof Error ? error.message : 'โหลดตัวละครไม่สำเร็จ'})
    })
    return () => controller.abort()
  }, [projectId])
  if (!projectId) return null
  const missing = data.projectId === projectId ? value.filter(selection => !characters.some(character => character.id === selection.id)) : []
  return <fieldset className="flex min-w-0 flex-col gap-3 rounded-lg border border-border p-3">
    <legend className="px-1 text-sm font-medium">{label}</legend>
    <p className="text-xs text-muted-foreground">{mode.startsWith('FL2VA') ? 'โหมดต่อฉากใช้เฟรมเดิมและคำบรรยายตัวละคร รูปและเสียงต้นแบบจะแนบเฉพาะ REF2VA' : 'เลือกตัวละครแล้วระบบใช้ REF2VA และแนบรูป ลักษณะ ชุด และเสียงที่บันทึกไว้ให้อัตโนมัติ'}</p>
    {value.length > 0 && !mode.startsWith('FL2VA') && <p className="text-xs text-primary">ระบบแนบรูปจากตัวละครที่เลือกให้อัตโนมัติ ไม่ต้องอัปโหลดรูปเดิมซ้ำด้านล่าง</p>}
    {failure?.projectId === projectId && <p role="alert" className="text-xs text-destructive">{failure.message}</p>}
    {data.projectId !== projectId && failure?.projectId !== projectId && <p className="text-xs text-muted-foreground">กำลังโหลดตัวละคร…</p>}
    {data.projectId === projectId && characters.length === 0 && <p className="text-xs text-muted-foreground">ยังไม่มีตัวละครในโปรเจกต์นี้</p>}
    {characters.map(character => {
      const selected = value.find(selection => selection.id === character.id)
      const checkboxId = `${id}-${character.id}`
      return <div key={character.id} className="flex min-w-0 items-start gap-3 rounded-lg bg-muted/30 p-2">
        <img src={characterImageUrl(character)} alt={character.name} className="size-14 shrink-0 rounded-md object-cover" loading="lazy" />
        <div className="flex min-w-0 flex-1 flex-col gap-2">
          <label htmlFor={checkboxId} className="flex items-center gap-2 text-sm font-medium">
            <input id={checkboxId} type="checkbox" checked={Boolean(selected)} onChange={event => onChange(event.target.checked ? [...value,{id:character.id,outfit:character.outfits[0]?.name ?? ''}] : value.filter(item => item.id !== character.id))} />
            <span className="break-words">{character.name}</span>
          </label>
          <p className="line-clamp-2 break-words text-xs text-muted-foreground">{character.appearance}</p>
          {selected && character.outfits.length > 0 && <select aria-label={`ชุดของ ${character.name}`} value={selected.outfit} onChange={event => onChange(value.map(item => item.id === character.id ? {...item,outfit:event.target.value} : item))} className="h-8 w-full rounded-md border border-input bg-background px-2 text-xs">
            {selected.outfit && !character.outfits.some(outfit => outfit.name === selected.outfit) && <option value={selected.outfit} disabled>ชุดเดิมถูกลบ กรุณาเลือกใหม่</option>}
            <option value="">ชุดแรกที่บันทึกไว้</option>
            {character.outfits.map(outfit => <option key={outfit.name} value={outfit.name}>{outfit.name}</option>)}
          </select>}
          <span className="text-[11px] text-muted-foreground">{character.image_count} รูป{character.voice_id ? ' · มีเสียงประจำตัว' : ''}</span>
        </div>
      </div>
    })}
    {missing.length > 0 && <div role="alert" className="flex flex-wrap items-center gap-2 text-xs text-destructive">ตัวละครที่เลือกบางตัวถูกลบแล้ว กรุณาเลือกใหม่<button type="button" className="underline" onClick={() => onChange(value.filter(item => !missing.some(old => old.id === item.id)))}>ล้างรายการที่หายไป</button></div>}
    <Link href={`/projects/${encodeURIComponent(projectId)}`} className="text-xs text-primary underline underline-offset-2">จัดการคลังตัวละครของโปรเจกต์</Link>
  </fieldset>
}
