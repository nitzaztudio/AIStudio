import { formatElapsed, historyTiming, type QueueTiming } from '@/lib/generation-timing'

interface StoredTiming {
  queueTime?:number|null;processingTime?:number|null;totalTime?:number|null;generationTime?:number|null
}

/** Live values arrive with queue polling; history values are immutable terminal measurements. */
export function GenerationTiming({queue,record}: {
  queue?:QueueTiming & {status?:string;created_at?:string;updated_at?:string}
  record?:StoredTiming
}) {
  const detailed=queue?queue.timing_version===1:record?.processingTime!=null
  if(!detailed){
    const total=record?.totalTime??record?.generationTime??(queue?historyTiming(queue).totalTime:null)
    return <span title="ข้อมูลเดิมไม่ได้บันทึกเวลาเริ่มประมวลผล จึงแยกเวลารอคิวไม่ได้">รวม (ข้อมูลเดิม): {formatElapsed(total)}</span>
  }
  const wait=queue?queue.queue_seconds:record?.queueTime
  const processing=queue?queue.processing_seconds:record?.processingTime
  const total=queue?queue.total_seconds:record?.totalTime
  return <>
    <span>รอคิว: {formatElapsed(wait)}</span>
    <span title="นับตั้งแต่ worker รับงาน รวมโหลดโมเดล การทำงานผ่าน ComfyUI และเก็บผลลัพธ์">สร้างจริง: {processing==null&&queue?.status==='PENDING'?'ยังไม่เริ่ม':formatElapsed(processing)}</span>
    <span>รวม: {formatElapsed(total)}</span>
  </>
}
