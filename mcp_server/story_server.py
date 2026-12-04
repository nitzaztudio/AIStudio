"""Isolated Phase 2 story tools. No generation endpoints."""
import copy
import re
import uuid
import httpx
from mcp.server.fastmcp import FastMCP
from api_client import get

mcp = FastMCP("h3-story-management")
FIELDS = {"title","action","camera","prompt","negative_prompt","dialogue","duration_seconds","characters","continuity_in","continuity_out"}

def ident(value):
    if not re.fullmatch("[a-f0-9]{32}", value):
        raise ValueError("Invalid ID")
    return value

def request(method, path, payload=None):
    allowed = (method == "POST" and path == "/api/story/") or (method == "PUT" and re.fullmatch(r"/api/story/[a-f0-9]{32}",path))
    if not allowed:
        raise ValueError("Endpoint forbidden")
    with httpx.Client(timeout=30,trust_env=False,follow_redirects=False) as client:
        response = client.request(method,"http://127.0.0.1:8000"+path,json=payload)
        response.raise_for_status()
        return response.json()

def load(story, revision):
    path = "/api/story/"+ident(story)
    plan = get(path)
    if plan["revision"] != revision:
        raise ValueError("Revision conflict; reload")
    return path, plan

def find(items, key):
    matches = [x for x in items if x["id"] == ident(key)]
    if len(matches) != 1:
        raise ValueError("Missing or duplicate ID")
    return matches[0]

def edit_shot(plan, shot, changes):
    if not changes or not set(changes) <= FIELDS:
        raise ValueError("Invalid shot fields")
    updated = copy.deepcopy(plan)
    target = find([s for c in updated["chapters"] for sc in c["scenes"] for s in sc["shots"]],shot)
    before = copy.deepcopy(target)
    target.update(copy.deepcopy(changes))
    target.update(approved=False,review_token=None)
    return updated,before,target

@mcp.tool()
def h3_story_get(story: str):
    """Read a story."""
    return get("/api/story/"+ident(story))

@mcp.tool()
def h3_story_create(title: str,premise: str,project_id: str,target_minutes: int=1,shot_seconds: int=10,characters: list[dict]|None=None,confirm: bool=False):
    """Preview or save a new portrait story. No video generation."""
    if not title.strip() or not premise.strip() or not 1<=target_minutes<=720 or not 3<=shot_seconds<=15:
        raise ValueError("Invalid settings")
    if not any(p["id"]==project_id for p in get("/api/projects",frontend=True)):
        raise ValueError("Project not found")
    payload=dict(title=title,premise=premise,project_id=project_id,target_minutes=target_minutes,shot_seconds=shot_seconds,aspect_ratio="9:16 (Portrait)",characters=characters or [],chapters=[])
    return request("POST","/api/story/",payload) if confirm else {"saved":False,"preview":payload}

@mcp.tool()
def h3_story_edit_shot(story: str,shot: str,revision: int,changes: dict,confirm: bool=False):
    """Preview or save a single shot edit, resetting its approval."""
    path,plan=load(story,revision)
    updated,before,after=edit_shot(plan,shot,changes)
    return request("PUT",path,updated) if confirm else {"saved":False,"before":before,"after":after,"revision":revision}

@mcp.tool()
def h3_story_add_item(story: str,revision: int,kind: str,title: str,duration_seconds: int,parent_id: str="",content: dict|None=None,confirm: bool=False):
    """Append an episode, scene or shot. Preview by default; never approves shots."""
    path,plan=load(story,revision)
    plan=copy.deepcopy(plan)
    extra=content or {}
    allowed={"episode":{"summary"},"scene":{"summary","location","time_of_day","continuity_in","continuity_out"},"shot":FIELDS-{"title","duration_seconds"}}
    if kind not in allowed or not set(extra)<=allowed[kind] or not title.strip():
        raise ValueError("Invalid item fields")
    if not 1<=duration_seconds<={"episode":43200,"scene":1800,"shot":30}[kind]:
        raise ValueError("Invalid duration")
    item=dict(extra,id=uuid.uuid4().hex,title=title,duration_seconds=duration_seconds)
    if kind=="episode":
        item["scenes"]=[]
        target=plan["chapters"]
    elif kind=="scene":
        item["shots"]=[]
        target=find(plan["chapters"],parent_id)["scenes"]
    else:
        item.update(approved=False,review_token=None)
        target=find([sc for c in plan["chapters"] for sc in c["scenes"]],parent_id)["shots"]
    target.append(item)
    return request("PUT",path,plan) if confirm else {"saved":False,"preview":item,"revision":revision}

if __name__=="__main__":
    mcp.run(transport="stdio")
