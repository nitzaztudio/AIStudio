"""Phase 3 read-only entrypoint. No submit, cancel, retry or upload."""
import math
import re
from mcp.server.fastmcp import FastMCP
from api_client import get, identifier

mcp=FastMCP("h3-generation-preview")
TYPES={"T2V","REF2VA","FL2VA","T2V_LOW","REF2VA_LOW","FL2VA_LOW"}
RATIOS={"1:1 (Square)","2:3 (Portrait Photo)","3:2 (Photo)","3:4 (Portrait Standard)","4:3 (Standard)","9:16 (Portrait Widescreen)","16:9 (Widescreen)","21:9 (Ultrawide)"}

@mcp.tool()
def h3_generation_preview(prompt: str, workflow: str="T2V_LOW", duration: float=10, aspect_ratio: str="9:16 (Portrait Widescreen)", megapixels: float=0.25, seed: int=-1, reference_names: list[str]|None=None, audio_reference_names: list[str]|None=None, first_frame_name: str="", last_frame_name: str=""):
    """Prepare a draft only. Does not check files or GPU, submit or build workflow."""
    refs=reference_names or []
    audio=audio_reference_names or []
    if workflow not in TYPES or aspect_ratio not in RATIOS or not prompt.strip():
        raise ValueError("Invalid workflow, ratio or prompt")
    if not math.isfinite(duration) or not (5 if workflow.endswith("_LOW") else 1)<=duration<=30:
        raise ValueError("Invalid duration")
    if not math.isfinite(megapixels) or not 0.1<=megapixels<=0.35:
        raise ValueError("Preview policy: 0.1 to 0.35 MP")
    if not -1<=seed<=2**53-1 or len(refs)>9 or len(audio)>3:
        raise ValueError("Invalid seed or reference count")
    for name in refs+audio+[x for x in (first_frame_name,last_frame_name) if x]:
        if not name or "/" in name or chr(92) in name or ":" in name or name in (".","..") or any(ord(c)<32 for c in name):
            raise ValueError("Only plain reference filenames allowed")
    if workflow.startswith("REF2VA") and (not refs or first_frame_name or last_frame_name):
        raise ValueError("REF2VA requires image references, not frame fields")
    if workflow.startswith("T2V") and (refs or audio or first_frame_name or last_frame_name):
        raise ValueError("T2V does not accept references")
    if workflow.startswith("FL2VA"):
        if audio or refs:
            raise ValueError("Use explicit frame fields for FL2VA")
        if not (first_frame_name or last_frame_name):
            raise ValueError("Frame required")
        if workflow=="FL2VA_LOW" and (not first_frame_name or last_frame_name):
            raise ValueError("GGUF supports first frame only")
    return {"submitted":False,"runtime_verified":False,"payload":dict(prompt=prompt,type=workflow,duration_seconds=duration,aspect_ratio=aspect_ratio,resolution=f"{megapixels} MP",seed=seed,reference_names=refs,audio_reference_names=audio,first_frame_name=first_frame_name or None,last_frame_name=last_frame_name or None),"warnings":["Reference existence, node compatibility and VRAM not checked","Sampling steps depend on workflow sigmas"]}

@mcp.tool()
def h3_generation_list_queue():
    """Read latest generation jobs."""
    return get("/api/generations/")

@mcp.tool()
def h3_generation_get_status(job_id: str):
    """Read one generation job."""
    return get("/api/generations/"+identifier(job_id))

@mcp.tool()
def h3_generation_check_comfyui():
    """Read backend ComfyUI diagnostics."""
    return get("/api/system/comfyui-check")

if __name__=="__main__":
    mcp.run(transport="stdio")
