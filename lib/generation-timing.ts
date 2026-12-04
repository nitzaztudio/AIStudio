/** Seconds spent by the worker, separate from video duration. Legacy generationTime is inclusive total. */
export interface QueueTiming {
  timing_version?: number
  started_at?: string | null
  finished_at?: string | null
  queue_seconds?: number | null
  processing_seconds?: number | null
  total_seconds?: number | null
}

function timestamp(value: unknown): Date | null {
  if(typeof value!=='string'||!value.trim())return null
  const date=new Date(value)
  return Number.isFinite(date.getTime())?date:null
}

export function historyTiming(payload: QueueTiming & {created_at?: string; updated_at?: string; status?: string}) {
  const created=timestamp(payload.created_at), updated=timestamp(payload.updated_at)
  const start=timestamp(payload.started_at), finish=timestamp(payload.finished_at)
  const diff=(a:Date|null,b:Date|null)=>a&&b&&b>=a?Number(((b.getTime()-a.getTime())/1000).toFixed(3)):null
  const legacyTotal=diff(created,updated)
  const valid=payload.timing_version===1&&created&&finish&&finish>=created&&
    (start?start>=created&&start<=finish:payload.status==='CANCELLED'||payload.status==='FAILED')
  return valid?{queueTime:diff(created,start??finish),processingTime:start?diff(start,finish):0,
    totalTime:diff(created,finish),startedAt:start,finishedAt:finish}:
    {queueTime:null,processingTime:null,totalTime:legacyTotal,startedAt:null,finishedAt:null}
}

export function formatElapsed(seconds: number | null | undefined): string {
  if(seconds==null||!Number.isFinite(seconds)||seconds<0)return '—'
  const value=Math.floor(seconds),hours=Math.floor(value/3600),minutes=Math.floor(value/60)%60,secs=value%60
  return hours?`${hours} ชม. ${minutes} นาที ${secs} วินาที`:minutes?`${minutes} นาที ${secs} วินาที`:`${secs} วินาที`
}
