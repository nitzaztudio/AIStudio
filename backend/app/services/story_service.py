"""File-backed story memory and a single resumable text-writing worker."""
from __future__ import annotations
import copy
import hashlib
import json
import math
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from app.services.story_models import StoryPlan, WriteRequest, Chapter, Scene, Shot


def now(): return datetime.now(timezone.utc).isoformat()
def budgets(total, count):
    q,r=divmod(total,count)
    return [q+(i<r) for i in range(count)]
def shots(plan):
    return [s for c in plan['chapters'] for sc in c['scenes'] for s in sc['shots']]
def shot_context(plan,shot):
    scene=next((sc for c in plan['chapters'] for sc in c['scenes'] if any(s['id']==shot['id'] for s in sc['shots'])),{})
    return {key:scene.get(key,'') for key in ('location','time_of_day','continuity_in','continuity_out')}

def shot_references(plan, shot):
    for chapter in plan['chapters']:
        for scene in chapter['scenes']:
            if any(s['id'] == shot['id'] for s in scene['shots']):
                return list(scene.get('reference_names') or chapter.get('reference_names') or [])
    return []

def fingerprint(plan, shot,include_references=True):
    from app.services.story_takes import METADATA
    content={k:v for k,v in shot.items() if k not in METADATA}
    content.update({k:plan[k] for k in ('style','project_id','characters','resolution','aspect_ratio','bible')})
    content['scene']=shot_context(plan,shot)
    if include_references: content['reference_names']=shot_references(plan,shot)
    return hashlib.sha256(json.dumps(content,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def compose_prompt(plan,shot):
    visual={'style':plan['style'],'visual_prompt':shot['prompt'],'action':shot['action'],'camera':shot['camera'],
            'setting':shot_context(plan,shot),'continuity_in':shot['continuity_in'],'continuity_out':shot['continuity_out']}
    return 'Visual production notes only; never speak or display these notes as text:\n'+json.dumps(visual,ensure_ascii=False)

class StoryError(ValueError):
    def __init__(self,message,status=400): super().__init__(message); self.status=status

class StoryService:
    def __init__(self,root,generator=None,producer=None,job_lookup=None,cast_lookup=None):
        self.base=Path(root).resolve()/'story'
        self.generator=generator; self.producer=producer; self.job_lookup=job_lookup; self.cast_lookup=cast_lookup
        self._lock=threading.RLock(); self._run_lock=threading.Lock(); self._producing=set()
        self._stop=threading.Event(); self._wake=threading.Event(); self._worker=None
        for job in self._list('jobs'):
            if job['status']=='running':
                job.update(status='interrupted',stage='Interrupted by restart',updated_at=now()); self._write('jobs',job)
    def _path(self,collection,id):
        if not re.fullmatch('[a-f0-9]{32}',id): raise StoryError('ไม่พบร่างเรื่องหรืองานนี้',404)
        return self.base/collection/(id+'.json')
    def _read(self,collection,id):
        try: return json.loads(self._path(collection,id).read_text(encoding='utf-8'))
        except FileNotFoundError: raise StoryError('ไม่พบร่างเรื่องหรืองานนี้',404)
    def _write(self,collection,data):
        path=self._path(collection,data['id']); path.parent.mkdir(parents=True,exist_ok=True)
        tmp=path.with_suffix('.'+uuid.uuid4().hex+'.tmp')
        try: tmp.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False),encoding='utf-8'); tmp.replace(path)
        finally: tmp.unlink(missing_ok=True)
    def _list(self,collection):
        records=[]
        for path in (self.base/collection).glob('*.json'):
            try: records.append(json.loads(path.read_text(encoding='utf-8')))
            except (OSError,ValueError): continue
        return sorted(records,key=lambda x:x.get('created_at',''),reverse=True)
    def get_plan(self,id):
        from app.services.story_takes import reconcile
        with self._lock:
            p=self._read('plans',id)
            changed=False
            for shot in shots(p):
                # Older releases hashed no reference_names field. Translate only
                # a verified unchanged legacy shot with no effective references.
                if (not shot.get('takes') and shot.get('job_id') and not shot_references(p,shot)
                        and shot.get('produced_fingerprint')==fingerprint(p,shot,False)):
                    shot['produced_fingerprint']=fingerprint(p,shot)
                    changed=True
                changed=reconcile(shot,self._lookup_take_job,p.get('created_at',now())) or changed
            # Queue observations do not change editable content. Save merges these
            # server-owned fields so a user's in-progress edits remain safe.
            if changed: self._write('plans',p)
            for shot in shots(p):
                fp=fingerprint(p,shot)
                for take in shot['takes']: take['is_current']=take.get('fingerprint')==fp
            return p
    def _lookup_take_job(self,job_id):
        result_id=hashlib.sha256(job_id.encode()).hexdigest()[:32]
        try: return {**self._read('results',result_id),'id':job_id}
        except StoryError: return self.job_lookup(job_id) if self.job_lookup else None

    def capture_result(self,job):
        """Called outside the GPU queue lock; persists results without a browser."""
        with self._lock:
            plans=[p for p in self._list('plans') if any(s.get('job_id')==job['id'] or
                    any(t['job_id']==job['id'] for t in s.get('takes',[])) for s in shots(p))]
            if not plans: return
            value={key:job.get(key) for key in ('status','seed','video_path','thumbnail_path','message')}
            value['id']=hashlib.sha256(job['id'].encode()).hexdigest()[:32]
            self._write('results',value)
            for p in plans: self.get_plan(p['id'])
    def list_plans(self):
        with self._lock: return [{k:p[k] for k in ('id','title','premise','target_minutes','revision','created_at','updated_at')} for p in self._list('plans')]
    def get_job(self,id):
        with self._lock: return self._read('jobs',id)
    def list_jobs(self,plan_id=None):
        with self._lock: return [j for j in self._list('jobs') if plan_id is None or j['plan_id']==plan_id]
    def _revision(self,p,revision):
        if p['revision']!=revision: raise StoryError('ร่างมีข้อมูลใหม่ กรุณาบันทึกสำรองแล้วเปิดร่างล่าสุดก่อนแก้ไขต่อ',409)
    def _active(self,id): return any(j['status'] in ('queued','running') for j in self.list_jobs(id))
    def _validate_cast(self,p):
        selected={c['id'] for c in p['characters']}
        if len(selected)!=len(p['characters']): raise StoryError('เลือกตัวละครซ้ำกันในเรื่อง')
        if selected:
            if not p['project_id']: raise StoryError('กรุณาเลือกโปรเจกต์ก่อนใช้ตัวละคร')
            if self.cast_lookup is None: raise StoryError('คลังตัวละครยังไม่พร้อม',503)
            if not selected <= {c['id'] for c in self.cast_lookup(p['project_id'])}: raise StoryError('ตัวละครต้องอยู่ในโปรเจกต์ที่เลือก')
        for s in shots(p):
            if len({c['id'] for c in s['characters']})!=len(s['characters']): raise StoryError('เลือกตัวละครซ้ำกันในช็อต')
            if not {c['id'] for c in s['characters']}<=selected: raise StoryError('กรุณาเลือกตัวละครในรายชื่อตัวละครของเรื่องก่อน')
        ids=[c['id'] for c in p['chapters']]+[sc['id'] for c in p['chapters'] for sc in c['scenes']]+[s['id'] for s in shots(p)]
        if len(ids)!=len(set(ids)): raise StoryError('รหัสตอน ฉาก หรือช็อตซ้ำกัน')
    def save_plan(self,payload,id=None):
        data=payload.model_dump() if hasattr(payload,'model_dump') else payload
        p=StoryPlan.model_validate(data).model_dump()
        with self._lock:
            old=self.get_plan(id) if id else None
            if old:
                self._revision(old,p['revision'])
                if self._active(id): raise StoryError('AI กำลังเขียน กรุณาหยุดงานหรือรอให้เสร็จก่อนแก้ไข',409)
            self._validate_cast(p)
            oldshots={s['id']:s for s in shots(old)} if old else {}
            for s in shots(p):
                prev=oldshots.get(s['id']); changed=not prev or fingerprint(p,s)!=fingerprint(old,prev)
                s['job_id']=prev['job_id'] if prev else None
                s['produced_fingerprint']=prev['produced_fingerprint'] if prev else None
                s['takes']=prev.get('takes',[]) if prev else []
                s['selected_take_id']=prev.get('selected_take_id') if prev else None
                explicit_review=s['approved'] and s['review_token'] and (not prev or s['review_token']!=prev['review_token'])
                if changed and not explicit_review: s.update(approved=False,review_token=None)
                elif s['approved']: s['review_token']=s['review_token'] or uuid.uuid4().hex
                else: s['review_token']=None
            p.update(id=id or uuid.uuid4().hex,revision=(old['revision'] if old else 0)+1,created_at=old['created_at'] if old else now(),updated_at=now())
            self._write('plans',p); return self.get_plan(p['id'])
    def enqueue(self,id,payload):
        req=WriteRequest.model_validate(payload).model_dump()
        with self._lock:
            p=self.get_plan(id); self._revision(p,req.pop('revision'))
            if self._active(id) or id in self._producing: raise StoryError('เรื่องนี้มีงานกำลังทำอยู่ กรุณารอหรือหยุดงานก่อน',409)
            if self.generator is None: raise StoryError('ระบบเขียนข้อความยังไม่พร้อม',503)
            if not p['premise'].strip(): raise StoryError('กรุณาระบุแนวคิดหรือโจทย์เรื่องก่อนให้ AI เขียน')
            if req['kind']=='chapter' and not any(c['id']==req['chapter_id'] for c in p['chapters']): raise StoryError('ไม่พบตอนนี้',404)
            if req['kind']=='shots' and not any(sc['id']==req['scene_id'] for c in p['chapters'] for sc in c['scenes']): raise StoryError('ไม่พบฉากนี้',404)
            if not req['replace']:
                existing=req['kind']=='outline' and p['chapters'] or req['kind']=='chapter' and any(c['scenes'] for c in p['chapters'] if c['id']==req['chapter_id'])
                if req['kind']=='shots':
                    existing=any(len(sc['shots'])>=math.ceil(sc['duration_seconds']/p['shot_seconds']) for c in p['chapters'] for sc in c['scenes'] if sc['id']==req['scene_id'])
                if existing: raise StoryError('มีเนื้อหาเดิมอยู่แล้ว ต้องยืนยันแทนที่ก่อนเขียนใหม่',409)
            j=dict(req,id=uuid.uuid4().hex,plan_id=id,status='queued',stage='queued',error=None,cancel_requested=False,created_at=now(),updated_at=now())
            self._write('jobs',j); self._wake.set(); return j
    def cancel(self,id):
        with self._lock:
            j=self.get_job(id)
            if j['status'] in ('queued','running'):
                j['cancel_requested']=True
                if j['status']=='queued': j['status']='cancelled'
                j['updated_at']=now(); self._write('jobs',j)
            return j
    def _persist_progress(self,p,j,stage):
        with self._lock:
            StoryPlan.model_validate(p)
            self._validate_cast(p)
            p['revision']+=1; p['updated_at']=now(); self._write('plans',p)
            current=self.get_job(j['id']); current.update(stage=stage,updated_at=now()); self._write('jobs',current)
        if current['cancel_requested'] or self._stop.is_set(): raise InterruptedError()
    def _check_cancel(self,job):
        if self._stop.is_set() or self.get_job(job['id'])['cancel_requested']: raise InterruptedError()

    def _generate(self,p,task,count,schema,context):
        if self.generator is None: raise StoryError('ระบบเขียนข้อความยังไม่พร้อม',503)
        memory={k:p[k] for k in ('title','premise','genre','style','synopsis','bible')}
        memory['selected_character_ids']=[x['id'] for x in p['characters']]
        memory['chapter_arc']=[{'number':i+1,'title':c['title'],'summary':c['summary'][:500]} for i,c in enumerate(p['chapters'])]
        if self.cast_lookup and p['project_id']:
            memory['cast']=[]
            for c in self.cast_lookup(p['project_id']):
                selection=next((x for x in p['characters'] if x['id']==c['id']),None)
                if selection:
                    outfit=next((o for o in c.get('outfits',[]) if o['name']==selection['outfit']),None)
                    memory['cast'].append({'id':c['id'],'name':c['name'],'appearance':c['appearance'],'clothing_visual_only':outfit['description'] if outfit else ''})
        instruction='TASK:'+task+'\n'+json.dumps(dict(count=count,schema=schema,instructions='You are a film screenwriter and MiniMax H3 prompt writer. Return one valid JSON object only, no markdown. Follow the schema and return exactly count items. Write plot, titles, synopsis, bible and dialogue in Thai; write each visual prompt in English. Design a complete beginning, escalating conflict, turning points and ending across the chapter arc. Give each shot one filmable action. The context contains the time budget and offset: fit brief dialogue within shot_seconds, close a scene only in its last batch. Use previous shot continuity. Never put dialogue or outfit labels inside visual prompts. Thai speech belongs only in dialogue, with exact speaker and text fields. Use only selected character IDs that actually appear in that shot; [] when none. All required strings must be present, use empty string where not needed. No production approvals or job IDs.',memory=memory,shot_seconds=p['shot_seconds'],context=context),ensure_ascii=False)
        data=self.generator(instruction)
        if not isinstance(data,dict): raise StoryError('AI ต้องส่งผลลัพธ์เป็น JSON object')
        key={'outline':'chapters','chapter':'scenes','shots':'shots'}[task]
        if not isinstance(data.get(key),list) or len(data[key])!=count: raise StoryError('Text provider returned incorrect '+key+' count')
        if not all(isinstance(x,dict) for x in data[key]): raise StoryError('Text provider returned invalid records')
        return data
    def run_job(self,id):
        with self._run_lock:
            j=self.get_job(id)
            if j['status']!='queued': return
            with self._lock:
                j.update(status='running',stage='กำลังเขียนด้วย Gemma ผ่าน ComfyUI',updated_at=now()); self._write('jobs',j)
            try:
                p=self.get_plan(j['plan_id']); kind=j['kind']
                if kind=='outline' or kind=='all' and (not p['chapters'] or j['replace']):
                    count=min(48,math.ceil(p['target_minutes']/10))
                    self._check_cancel(j)
                    data=self._generate(p,'outline',count,'title,synopsis,bible,chapters:[{title,summary}]',{})
                    for key in ('title','synopsis','bible'):
                        if not isinstance(data.get(key),str): raise StoryError('Outline missing '+key)
                        p[key]=data[key]
                    p['chapters']=[Chapter(title=x.get('title',''),summary=x.get('summary',''),duration_seconds=duration).model_dump() for x,duration in zip(data['chapters'],budgets(max(1,round(p['target_minutes']*60)),count))]
                    self._persist_progress(p,j,'outline')
                for c in p['chapters']:
                    if kind=='chapter' and c['id']!=j['chapter_id']: continue
                    if kind in ('chapter','all') and (not c['scenes'] or kind=='chapter' and j['replace']):
                        count=min(30,math.ceil(c['duration_seconds']/120))
                        self._check_cancel(j)
                        data=self._generate(p,'chapter',count,'scenes:[{title,summary,location,time_of_day,continuity_in,continuity_out}]',{'chapter':{k:v for k,v in c.items() if k!='scenes'}})
                        c['scenes']=[Scene(**{**x,'id':uuid.uuid4().hex,'shots':[],'duration_seconds':duration}).model_dump() for x,duration in zip(data['scenes'],budgets(c['duration_seconds'],count))]
                        self._persist_progress(p,j,'chapter '+c['title'])
                    for sc in c['scenes']:
                        if kind not in ('shots','all') or kind=='shots' and sc['id']!=j['scene_id']: continue
                        if kind=='shots' and j['replace']: sc['shots']=[]
                        durations=[min(p['shot_seconds'],sc['duration_seconds']-i) for i in range(0,sc['duration_seconds'],p['shot_seconds'])]
                        while len(sc['shots'])<len(durations):
                            offset=len(sc['shots']); count=min(12,len(durations)-offset)
                            self._check_cancel(j)
                            data=self._generate(p,'shots',count,'shots:[{title,action,camera,prompt,negative_prompt,dialogue:[{speaker,text}],character_ids:[],continuity_in,continuity_out}]',{'chapter':{k:v for k,v in c.items() if k!='scenes'},'scene':{k:v for k,v in sc.items() if k!='shots'},'previous_shots':[{k:x.get(k) for k in ('title','action','camera','continuity_out','dialogue')} for x in sc['shots'][-2:]],'offset':offset,'total_shots':len(durations),'target_durations':durations[offset:offset+count]})
                            batch=[]; selected={x['id']:x for x in p['characters']}
                            for i,x in enumerate(data['shots']):
                                ids=x.get('character_ids')
                                if not isinstance(ids,list) or any(not isinstance(v,str) or v not in selected for v in ids) or len(ids)!=len(set(ids)): raise StoryError('Invalid generated character_ids')
                                if not isinstance(x.get('prompt'),str) or not x['prompt'].strip(): raise StoryError('Generated shot missing visual prompt')
                                batch.append(Shot(**{**x,'id':uuid.uuid4().hex,'characters':[selected[v] for v in ids],'duration_seconds':durations[offset+i],'approved':False,'review_token':None,'job_id':None,'produced_fingerprint':None}).model_dump())
                            sc['shots'].extend(batch); self._persist_progress(p,j,c['title']+' / '+sc['title']+' / '+str(len(sc['shots']))+'/'+str(len(durations))+' shots')
                            if kind=='shots': break
                status='completed'; error=None
            except InterruptedError: status='cancelled'; error=None
            except Exception as exc: status='failed'; error=str(exc)
            with self._lock:
                j=self.get_job(id); j.update(status=status,error=error,updated_at=now()); self._write('jobs',j)
    def start(self):
        if self._worker and self._worker.is_alive(): return
        self._stop.clear()
        def loop():
            while not self._stop.is_set():
                pending=[j for j in reversed(self.list_jobs()) if j['status']=='queued']
                if pending: self.run_job(pending[0]['id'])
                else: self._wake.wait(1); self._wake.clear()
        self._worker=threading.Thread(target=loop,name='story-writer',daemon=True); self._worker.start()
    def stop(self):
        self._stop.set(); self._wake.set()
        if self._worker: self._worker.join(timeout=2)
    def produce(self,id,shot_id,revision,seed_mode='new'):
        from app.services.story_takes import make_take
        import secrets
        with self._lock:
            p=self.get_plan(id); self._revision(p,revision)
            if self._active(id) or id in self._producing: raise StoryError('เรื่องนี้มีงานกำลังทำอยู่ กรุณารอหรือหยุดงานก่อน',409)
            shot=next((s for s in shots(p) if s['id']==shot_id),None)
            if not shot: raise StoryError('ไม่พบช็อตนี้',404)
            self._validate_cast(p)
            if not shot['approved'] or not shot['review_token']: raise StoryError('กรุณาตรวจและยืนยันช็อตนี้ก่อนผลิต',409)
            fp=fingerprint(p,shot)
            if shot['job_id'] and self.job_lookup:
                existing=self.job_lookup(shot['job_id'])
                if existing and (str(existing.get('status','')).upper() in ('QUEUED','PENDING','RUNNING','PROCESSING','UPLOADING')): return {'plan':p,'job':existing}
            if self.producer is None: raise StoryError('ระบบผลิตวิดีโอยังไม่พร้อม',503)
            if not shot['prompt'].strip(): raise StoryError('กรุณาใส่ Prompt ก่อนผลิตช็อต')
            token=shot['review_token']
            references=shot_references(p,shot)
            payload=dict(project_id=p['project_id'],characters=shot['characters'],prompt=compose_prompt(p,shot),negative_prompt=shot['negative_prompt'],type='REF2VA_LOW' if shot['characters'] or references else 'T2V_LOW',reference_names=references,resolution=p['resolution'],aspect_ratio=p['aspect_ratio'],duration_seconds=shot['duration_seconds'])
            payload['dialogue']=[dict(line) for line in shot['dialogue']]
            if seed_mode not in ('new','same'): raise StoryError('โหมด Seed ไม่ถูกต้อง')
            selected=next((t for t in shot.get('takes',[]) if t['job_id']==shot.get('selected_take_id')),None)
            if seed_mode=='same':
                if not selected or selected.get('seed') is None or selected['seed']<0:
                    self._producing.discard(id)
                    raise StoryError('ยังไม่มี Seed ของเทกหลักให้ใช้ซ้ำ กรุณาเลือกเทกที่สร้างสำเร็จก่อน',409)
                payload['seed']=selected['seed']
            # History uses Prisma Int; stay within its signed 32-bit range.
            else: payload['seed']=secrets.randbelow(2**31)
            self._producing.add(id)
        try:
            job=self.producer(payload)
            if not isinstance(job,dict) or not job.get('id'): raise StoryError('ระบบวิดีโอไม่คืนรหัสงานที่ถูกต้อง')
            with self._lock:
                current=self.get_plan(id); target=next((s for s in shots(current) if s['id']==shot_id),None)
                if target:
                    target.setdefault('takes',[]).append(make_take(job,fp,payload,now()))
                    target.update(job_id=job['id'],produced_fingerprint=fp)
                    if target['review_token']!=token: target.update(approved=False,review_token=None)
                    current.update(revision=current['revision']+1,updated_at=now()); self._write('plans',current)
                return {'plan':current,'job':job}
        finally:
            with self._lock: self._producing.discard(id)

    def _take(self,id,shot_id,revision,job_id):
        p=self.get_plan(id); self._revision(p,revision)
        if self._active(id): raise StoryError('AI กำลังเขียน กรุณารอให้เสร็จก่อนตรวจหรือเลือกเทก',409)
        shot=next((s for s in shots(p) if s['id']==shot_id),None)
        if not shot: raise StoryError('ไม่พบช็อตนี้',404)
        take=next((t for t in shot.get('takes',[]) if t['job_id']==job_id),None)
        if not take: raise StoryError('ไม่พบเทกในช็อตนี้',404)
        return p,shot,take

    def _save_take_change(self,p):
        p.update(revision=p['revision']+1,updated_at=now())
        self._write('plans',p)
        return self.get_plan(p['id'])

    def select_take(self,id,shot_id,revision,job_id):
        with self._lock:
            p,shot,take=self._take(id,shot_id,revision,job_id)
            if take['status']!='DONE' or not take.get('video_path'):
                raise StoryError('เลือกเทกหลักได้เฉพาะวิดีโอที่สร้างสำเร็จแล้ว',409)
            shot['selected_take_id']=job_id
            return self._save_take_change(p)

    def review_take(self,id,shot_id,revision,job_id,status,note):
        with self._lock:
            p,shot,take=self._take(id,shot_id,revision,job_id)
            if status not in ('pending','passed','changes_requested') or not isinstance(note,str) or len(note)>4000:
                raise StoryError('สถานะตรวจหรือโน้ตไม่ถูกต้อง')
            if take['status']!='DONE' or not take.get('video_path'):
                raise StoryError('กรุณารอวิดีโอสร้างสำเร็จก่อนตรวจคลิป',409)
            if status=='passed' and take.get('fingerprint')!=fingerprint(p,shot):
                raise StoryError('เทกนี้มาจากบทเดิม กรุณาผลิตตามบทล่าสุดก่อนให้ผ่าน',409)
            take.update(review_status=status,review_note=note)
            return self._save_take_change(p)

    def editor_input(self,id,revision):
        with self._lock:
            p=self.get_plan(id); self._revision(p,revision)
            selected=[]
            for shot in shots(p):
                take=next((t for t in shot.get('takes',[]) if t['job_id']==shot.get('selected_take_id')),None)
                if (take and take['status']=='DONE' and take.get('video_path')
                        and take['review_status']=='passed' and take.get('fingerprint')==fingerprint(p,shot)):
                    selected.append(dict(path=take['video_path'],label=shot['title'] or 'ช็อต',volume=1))
            if not selected: raise StoryError('ยังไม่มีเทกหลักที่ผ่านตรวจและตรงกับบทปัจจุบัน',409)
            if len(selected)>100: raise StoryError('Editor รองรับไม่เกิน 100 ช็อตต่อร่าง กรุณาแยกเรื่องเป็นตอนก่อน',400)
            return dict(title=p['title'] or 'Story',project_id=p['project_id'],shots=selected)
