"""Phase 2 entrypoint. Approval changes only; no production endpoints."""
import copy
import uuid
from story_writer_server import mcp
from story_server import load, find, request, get, ident
from story_validation import validate_story

@mcp.tool()
def h3_story_list():
    """List saved stories."""
    return get("/api/story/")

@mcp.tool()
def h3_story_review_shot(story: str, shot: str, revision: int, approved: bool, confirm: bool=False):
    """Preview approval or revocation of one shot. Confirm only after human review."""
    path,plan=load(story,revision)
    updated=copy.deepcopy(plan)
    target=find([s for c in updated["chapters"] for sc in c["scenes"] for s in sc["shots"]],shot)
    if approved:
        report=validate_story(updated)
        # Block approval on any script error, but allow unfinished duration budgets.
        if report["errors"]:
            return {"saved":False,"blocked":True,"validation":report}
    preview={"saved":False,"revision":revision,"shot":target,"requested_approval":approved}
    if not confirm:
        return preview
    target.update(approved=approved,review_token=uuid.uuid4().hex if approved else None)
    return request("PUT",path,updated)

if __name__=="__main__":
    mcp.run(transport="stdio")
