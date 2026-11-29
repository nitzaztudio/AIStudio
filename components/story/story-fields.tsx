'use client'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
export function StoryField({label,value,onChange,rows,maxLength=8000,hint}:{label:string;value:string;onChange:(value:string)=>void;rows?:number;maxLength?:number;hint?:string}) {
  return <label className="flex min-w-0 flex-col gap-1.5 text-sm"><span className="font-medium">{label}</span>{rows?<Textarea aria-label={label} value={value} rows={rows} maxLength={maxLength} onChange={e=>onChange(e.target.value)}/>:<Input aria-label={label} value={value} maxLength={maxLength} onChange={e=>onChange(e.target.value)}/>} {hint?<span className="text-xs leading-relaxed text-muted-foreground">{hint}</span>:null}</label>
}
export function StoryNumber({label,value,onChange,min=1,max=43200}:{label:string;value:number;onChange:(value:number)=>void;min?:number;max?:number}) {
  return <label className="flex min-w-0 flex-col gap-1.5 text-sm"><span className="font-medium">{label}</span><Input key={value} aria-label={label} type="number" min={min} max={max} step="any" defaultValue={value} onKeyDown={e=>{if(e.key==='Enter')e.currentTarget.blur()}} onBlur={e=>{const n=Number(e.target.value);const next=Math.max(min,Math.min(max,Number.isFinite(n)?n:value));if(next!==value)onChange(next);else e.currentTarget.value=String(value)}}/></label>
}
export const storySelect='h-9 w-full min-w-0 rounded-lg border border-input bg-background px-2 text-sm'
export const storyDuration=(seconds:number)=>`${Math.floor(seconds/60)}:${Math.floor(seconds%60).toString().padStart(2,'0')}`
