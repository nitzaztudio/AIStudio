"""Local stdio staging and review-status tools; no approval or submit tools."""
from mcp.server.fastmcp import FastMCP
from generation_preview_server import (
    h3_generation_preview, h3_generation_list_queue,
    h3_generation_get_status, h3_generation_check_comfyui,
)
from generation_journal import stage, inspect

mcp = FastMCP('h3-generation-review')
for tool in (h3_generation_preview, h3_generation_list_queue,
             h3_generation_get_status, h3_generation_check_comfyui):
    mcp.tool()(tool)


@mcp.tool()
def h3_generation_stage(prompt: str, workflow: str = 'T2V_LOW', duration: float = 10,
                        aspect_ratio: str = '9:16 (Portrait Widescreen)', megapixels: float = 0.25,
                        seed: int = -1, reference_names: list[str] | None = None,
                        audio_reference_names: list[str] | None = None,
                        first_frame_name: str = '', last_frame_name: str = ''):
    """Validate and store a draft for local owner review. Never produces video."""
    preview = h3_generation_preview(prompt, workflow, duration, aspect_ratio, megapixels, seed,
                                    reference_names, audio_reference_names, first_frame_name, last_frame_name)
    return {'submitted': False, 'draft': stage(preview['payload']), 'warnings': preview['warnings']}


@mcp.tool()
def h3_generation_review_status(draft_id: str):
    """Read the immutable draft and owner review state. Cannot approve or submit."""
    return inspect(draft_id)


if __name__ == '__main__':
    mcp.run(transport='stdio')
