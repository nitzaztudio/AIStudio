"""Phase 2 combined MCP entrypoint; writing jobs only, no video production."""
import re
import httpx
from story_server import mcp, ident, load, get
from story_validation import validate_story

def job_request(method,path,payload=None):
    patterns={"GET":r"/api/story/[a-f0-9]{32}/jobs","POST":r"/api/story/(?:[a-f0-9]{32}/write|jobs/[a-f0-9]{32}/cancel)"}
    if method not in patterns or not re.fullmatch(patterns[method],path):
        raise ValueError("Job endpoint forbidden")
    with httpx.Client(timeout=30,trust_env=False,follow_redirects=False) as client:
        response=client.request(method,"http://127.0.0.1:8000"+path,json=payload)
        response.raise_for_status()
        return response.json()

@mcp.tool()
def h3_story_validate(story: str):
    """Read and validate saved script; never approve or generate."""
    return validate_story(get("/api/story/"+ident(story)))

@mcp.tool()
def h3_story_list_jobs(story: str):
    """List text-writing jobs for a story."""
    return job_request("GET","/api/story/"+ident(story)+"/jobs")

@mcp.tool()
def h3_story_write(story: str,revision: int,kind: str,chapter_id: str="",scene_id: str="",confirm: bool=False):
    """Preview or enqueue local AI writing. Existing content is not replaced."""
    path,plan=load(story,revision)
    if kind not in ("outline","chapter","shots","all"):
        raise ValueError("Invalid writing kind")
    if not plan.get("premise","").strip():
        raise ValueError("Missing premise")
    payload=dict(kind=kind,revision=revision,replace=False)
    if kind=="chapter":
        if not any(c["id"]==ident(chapter_id) for c in plan["chapters"]):
            raise ValueError("Chapter not found")
        payload["chapter_id"]=chapter_id
    if kind=="shots":
        if not any(sc["id"]==ident(scene_id) for c in plan["chapters"] for sc in c["scenes"]):
            raise ValueError("Scene not found")
        payload["scene_id"]=scene_id
    return job_request("POST",path+"/write",payload) if confirm else {"queued":False,"preview":payload}

@mcp.tool()
def h3_story_cancel_job(story: str,job_id: str,confirm: bool=False):
    """Preview or cancel an active text-writing job belonging to this story."""
    jobs=h3_story_list_jobs(story)
    matches=[j for j in jobs if j["id"]==ident(job_id)]
    if len(matches)!=1 or matches[0]["status"] not in ("queued","running"):
        raise ValueError("Active writing job not found")
    return job_request("POST","/api/story/jobs/"+job_id+"/cancel") if confirm else {"cancelled":False,"preview":matches[0]}

if __name__=="__main__":
    mcp.run(transport="stdio")
