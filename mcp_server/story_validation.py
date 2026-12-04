"""Read-only script checks; warnings are not production approval."""
import math

def validate_story(plan):
    issues=[]
    def issue(level, location, message):
        issues.append(dict(level=level,location=location,message=message))
    cast={c["id"] for c in plan.get("characters",[])}
    seen=set()
    total=0
    count=0
    for ci,c in enumerate(plan.get("chapters",[]),1):
        chapter_total=0
        for si,sc in enumerate(c.get("scenes",[]),1):
            scene_total=0
            previous=None
            for ni,s in enumerate(sc.get("shots",[]),1):
                loc=f"EP{ci}/Scene{si}/Shot{ni}"
                count+=1
                sid=s.get("id")
                if not sid or sid in seen:
                    issue("error",loc,"Missing or duplicate shot ID")
                seen.add(sid)
                duration=s.get("duration_seconds",0)
                if isinstance(duration,bool) or not isinstance(duration,(int,float)) or not math.isfinite(duration) or not 1<=duration<=30:
                    issue("error",loc,"Invalid shot duration")
                    duration=0
                scene_total+=duration
                if not str(s.get("prompt","")).strip():
                    issue("error",loc,"Missing visual prompt")
                ids=[x.get("id") for x in s.get("characters",[])]
                if len(ids)!=len(set(ids)) or not set(ids)<=cast:
                    issue("error",loc,"Invalid shot cast")
                for line in s.get("dialogue",[]):
                    if not str(line.get("speaker","")).strip() or not str(line.get("text","")).strip():
                        issue("error",loc,"Incomplete dialogue line")
                if previous and (not previous.get("continuity_out") or not s.get("continuity_in")):
                    issue("warning",loc,"Missing adjacent continuity notes")
                if not s.get("approved") or not s.get("review_token"):
                    issue("warning",loc,"Shot not reviewed")
                previous=s
            if abs(scene_total-sc.get("duration_seconds",0))>0.01:
                issue("warning",f"EP{ci}/Scene{si}","Shot durations differ from scene budget")
            chapter_total+=scene_total
        if abs(chapter_total-c.get("duration_seconds",0))>0.01:
            issue("warning",f"EP{ci}","Shot durations differ from episode budget")
        total+=chapter_total
    if not count:
        issue("error","Story","No shots")
    return {"shot_count":count,"duration_seconds":total,"issues":issues,
            "errors":sum(i["level"]=="error" for i in issues),
            "warnings":sum(i["level"]=="warning" for i in issues)}
