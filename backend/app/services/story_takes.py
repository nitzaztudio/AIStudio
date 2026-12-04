"""Server-owned take history; independent of script approval."""
from copy import deepcopy

ACTIVE = {'QUEUED', 'PENDING', 'RUNNING', 'PROCESSING', 'UPLOADING'}
TERMINAL = {'DONE', 'FAILED', 'CANCELLED', 'INTERRUPTED', 'UNAVAILABLE'}
METADATA = {'takes', 'selected_take_id', 'approved', 'review_token', 'job_id', 'produced_fingerprint', 'id'}


def make_take(job, fingerprint, snapshot, created_at):
    return dict(job_id=job['id'], created_at=created_at, fingerprint=fingerprint,
                status=job.get('status', 'PENDING'), seed=job.get('seed'),
                video_path=job.get('video_path'), thumbnail_path=job.get('thumbnail_path'),
                message=job.get('message') or '', review_status='pending', review_note='',
                snapshot=deepcopy(snapshot))


def reconcile(shot, lookup, timestamp):
    before = deepcopy(shot)
    shot.setdefault('takes', [])
    shot.setdefault('selected_take_id', None)
    if shot.get('job_id') and not any(t['job_id'] == shot['job_id'] for t in shot['takes']):
        job = lookup(shot['job_id']) if lookup else None
        shot['takes'].append(make_take(job or {'id': shot['job_id'], 'status': 'UNAVAILABLE'},
                                       shot.get('produced_fingerprint'), {}, timestamp))
    for take in shot['takes']:
        if take['status'] not in TERMINAL or take['status'] == 'UNAVAILABLE':
            job = lookup(take['job_id']) if lookup else None
            if job:
                for key in ('status', 'seed', 'video_path', 'thumbnail_path', 'message'):
                    if job.get(key) is not None:
                        take[key] = job[key]
            elif lookup and take['status'] in ACTIVE:
                take.update(status='UNAVAILABLE', message='ไม่พบงานในคิวเดิม กรุณาตรวจประวัติหรือผลิตใหม่')
    if not shot['selected_take_id']:
        completed = next((t for t in shot['takes'] if t['status'] == 'DONE' and t.get('video_path')), None)
        if completed:
            shot['selected_take_id'] = completed['job_id']
    return shot != before
