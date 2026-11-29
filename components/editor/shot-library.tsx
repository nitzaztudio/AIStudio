'use client'

import { Plus, RefreshCw } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { getMediaUrl } from '@/lib/backend'
import type { EditorLibraryShot, EditorProject } from '@/lib/editor'

export const editorSelectClass = 'h-9 w-full min-w-0 rounded-lg border border-input bg-background px-2 text-sm'

export function ShotLibrary({ shots, projects, filter, search, loading, error, onFilter, onSearch, onAdd, onRefresh, disabled }: {
  shots: EditorLibraryShot[]; projects: EditorProject[]; filter: string; search: string
  loading: boolean; error: string; disabled: boolean
  onFilter: (id: string) => void; onSearch: (text: string) => void
  onAdd: (shot: EditorLibraryShot) => void; onRefresh: () => void
}) {
  const visible = shots.filter(s => (!filter || s.projectId === filter) && s.prompt.toLowerCase().includes(search.toLowerCase()))
  return <Card>
    <CardHeader>
      <CardTitle>1. เลือก Shot</CardTitle>
      <CardDescription>เพิ่มคลิปจากประวัติลงใน EP ตามลำดับที่ต้องการ ใช้คลิปซ้ำได้</CardDescription>
    </CardHeader>
    <CardContent className="flex flex-col gap-3">
      <label className="flex flex-col gap-1 text-sm">กรองโปรเจกต์
        <select aria-label="กรองโปรเจกต์" className={editorSelectClass} value={filter} onChange={e => onFilter(e.target.value)}>
          <option value="">ทุกโปรเจกต์</option>
          {projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
      </label>
      <Input aria-label="ค้นหา Shot" placeholder="ค้นหาจาก prompt…" value={search} onChange={e => onSearch(e.target.value)} />
      <Button variant="outline" size="sm" onClick={onRefresh} disabled={loading}><RefreshCw data-icon="inline-start" />รีเฟรชคลัง</Button>
      {error ? <p role="alert" className="text-sm text-destructive">{error}</p> : null}
      {loading ? <p role="status" className="text-sm text-muted-foreground">กำลังโหลดคลิป…</p> : null}
      {!loading && !visible.length ? <p className="py-6 text-center text-sm text-muted-foreground">ยังไม่มี Shot ที่ตรงกับตัวกรอง สร้างคลิปให้เสร็จก่อนแล้วกดรีเฟรช</p> : null}
      <div className="grid max-h-[38rem] grid-cols-1 gap-3 overflow-y-auto sm:grid-cols-2 xl:grid-cols-1">
        {visible.map(shot => <article key={shot.id} className="flex min-w-0 flex-col gap-2 rounded-lg border border-border p-2">
          <video controls preload="none" className="aspect-video w-full rounded-md bg-muted" src={getMediaUrl(shot.videoPath!) || undefined} poster={shot.thumbnailPath ? getMediaUrl(shot.thumbnailPath) || undefined : undefined} aria-label={shot.prompt.slice(0, 100)} />
          <p className="line-clamp-2 break-words text-xs" title={shot.prompt}>{shot.prompt}</p>
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs text-muted-foreground">{shot.duration ? `${shot.duration.toFixed(1)} วินาที` : 'คลิปพร้อมใช้'}</span>
            <Button size="sm" variant="secondary" disabled={disabled} onClick={() => onAdd(shot)}><Plus data-icon="inline-start" />เพิ่ม Shot</Button>
          </div>
        </article>)}
      </div>
    </CardContent>
  </Card>
}
