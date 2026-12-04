import { BACKEND_URL, type QueueJobResponse } from '@/lib/backend'
import type { CharacterSelection } from '@/lib/characters'
export type TakeReviewStatus = 'pending'|'passed'|'changes_requested'
export interface StoryTake { job_id:string; created_at:string; fingerprint:string|null; status:string; seed:number|null; video_path:string|null; thumbnail_path:string|null; message:string; review_status:TakeReviewStatus; review_note:string; is_current?:boolean; snapshot:Record<string,unknown> }
export interface StoryShot { id:string; title:string; action:string; camera:string; prompt:string; negative_prompt:string; dialogue:{speaker:string;text:string}[]; duration_seconds:number; characters:CharacterSelection[]; continuity_in:string; continuity_out:string; approved:boolean; review_token:string|null; job_id:string|null; produced_fingerprint:string|null; takes?:StoryTake[]; selected_take_id?:string|null }
export interface StoryScene { id:string; title:string; summary:string; location:string; time_of_day:string; continuity_in:string; continuity_out:string; duration_seconds:number; shots:StoryShot[]; reference_names?:string[] }
export interface StoryChapter { id:string; title:string; summary:string; duration_seconds:number; scenes:StoryScene[]; reference_names?:string[] }
export interface StoryInput { title:string; premise:string; genre:string; target_minutes:number; shot_seconds:number; style:string; project_id:string|null; characters:CharacterSelection[]; resolution:string; aspect_ratio:string; synopsis:string; bible:string; chapters:StoryChapter[] }
export interface StoryPlan extends StoryInput { id:string; revision:number; created_at:string; updated_at:string }
export interface StorySummary { id:string; title:string; revision:number; updated_at:string; target_minutes:number }
export interface StoryJob { id:string; plan_id:string; kind:'outline'|'chapter'|'shots'|'all'; status:'queued'|'running'|'completed'|'failed'|'cancelled'|'interrupted'; stage:string; error:string|null; cancel_requested:boolean; created_at:string; updated_at:string; chapter_id?:string|null; scene_id?:string|null }
export const emptyStory = ():StoryInput => ({title:'',premise:'',genre:'Drama',target_minutes:90,shot_seconds:8,style:'Cinematic, natural light',project_id:null,characters:[],resolution:'0.5 MP',aspect_ratio:'16:9 (Widescreen)',synopsis:'',bible:'',chapters:[]})
export const storyId = () => crypto.randomUUID().replaceAll('-','')
export const isWriting = (job:StoryJob) => job.status === 'queued' || job.status === 'running'
export function invalidateStory(plan:StoryInput):StoryInput { return {...plan,chapters:plan.chapters.map(chapter=>({...chapter,scenes:chapter.scenes.map(scene=>({...scene,shots:scene.shots.map(shot=>({...shot,approved:false,review_token:null}))}))}))} }
export async function storyRequest<T>(path:string, method='GET',body?:unknown,signal?:AbortSignal):Promise<T> {
 const response=await fetch(`${BACKEND_URL}/api/story${path}`,{method,headers:body===undefined?undefined:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',signal:signal??AbortSignal.timeout(180000)})
 const data=await response.json().catch(()=>null)
 if(!response.ok) throw new Error(typeof data?.detail==='string'?data.detail: data?.detail?JSON.stringify(data.detail):`Story request failed (${response.status})`)
 return data as T
}

export const resetShotReview=(shot:StoryShot):StoryShot=>({...shot,approved:false,review_token:null})
export const newStoryShot=(seconds:number):StoryShot=>({id:storyId(),title:'ช็อตใหม่',action:'',camera:'',prompt:'',negative_prompt:'',dialogue:[],duration_seconds:seconds,characters:[],continuity_in:'',continuity_out:'',approved:false,review_token:null,job_id:null,produced_fingerprint:null})
export function storyCounts(plan:StoryInput){const scenes=plan.chapters.flatMap(c=>c.scenes),shots=scenes.flatMap(s=>s.shots);return {chapters:plan.chapters.length,scenes:scenes.length,shots:shots.length,seconds:shots.reduce((sum,s)=>sum+s.duration_seconds,0),produced:shots.filter(s=>s.job_id).length,expectedShots:scenes.reduce((sum,s)=>sum+Math.ceil(s.duration_seconds/plan.shot_seconds),0)}}
export interface StoryWrite{kind:StoryJob['kind'];chapter_id?:string;scene_id?:string;replace?:boolean;revision:number}
export const storyPlans=()=>storyRequest<StorySummary[]>('/')
export const storyPlan=(id:string)=>storyRequest<StoryPlan>(`/${id}`)
export const saveStory=(plan:StoryInput,id?:string,revision=0)=>storyRequest<StoryPlan>(id?`/${id}`:'/',id?'PUT':'POST',{...plan,revision})
export const writeStory=(id:string,request:StoryWrite)=>storyRequest<StoryJob>(`/${id}/write`,'POST',request)
export const storyJobs=(id:string)=>storyRequest<StoryJob[]>(`/${id}/jobs`)
export const cancelStoryJob=(id:string)=>storyRequest<StoryJob>(`/jobs/${id}/cancel`,'POST')
export const produceStoryShot=(id:string,shotId:string,revision:number,seed_mode:'new'|'same'='new')=>storyRequest<{plan:StoryPlan;job:QueueJobResponse}>(`/${id}/shots/${shotId}/produce`,'POST',{revision,seed_mode})
export const selectStoryTake=(id:string,shotId:string,revision:number,job_id:string)=>storyRequest<StoryPlan>(`/${id}/shots/${shotId}/select-take`,'POST',{revision,job_id})
export const reviewStoryTake=(id:string,shotId:string,revision:number,job_id:string,status:TakeReviewStatus,note:string)=>storyRequest<StoryPlan>(`/${id}/shots/${shotId}/review-take`,'POST',{revision,job_id,status,note})
export const storyEditorInput=(id:string,revision:number)=>storyRequest<{title:string;project_id:string|null;shots:{path:string;label:string;volume:number}[]}>(`/${id}/editor-input`,'POST',{revision})
export const selectedStoryTake=(shot:StoryShot)=>shot.takes?.find(t=>t.job_id===shot.selected_take_id)
export const takeReviewLabels:Record<TakeReviewStatus,string>={pending:'รอตรวจ',passed:'ผ่าน',changes_requested:'ส่งแก้'}
export async function getStoryVideoJob(id:string):Promise<QueueJobResponse>{const response=await fetch(`${BACKEND_URL}/api/generations/${encodeURIComponent(id)}`,{cache:'no-store',signal:AbortSignal.timeout(15000)});if(!response.ok)throw new Error('ไม่พบงานวิดีโอในคิวปัจจุบัน ตรวจได้จากหน้าประวัติ หรือสั่งผลิตช็อตนี้ใหม่');return response.json()}
