from mcp.server.fastmcp import FastMCP
from api_client import get, identifier

mcp = FastMCP("h3-studio-readonly")

@mcp.tool()
def h3_health() -> dict:
    """Check local H3 backend health."""
    return get("/api/system/health")

@mcp.tool()
def h3_list_projects():
    """List Studio projects."""
    return get("/api/projects", frontend=True)

@mcp.tool()
def h3_list_characters(project_id: str):
    """List characters and outfits for a project."""
    return get("/api/characters/" + identifier(project_id))

@mcp.tool()
def h3_list_stories():
    """List saved stories."""
    return get("/api/story/")

@mcp.tool()
def h3_get_story(story_id: str):
    """Read a saved story."""
    return get("/api/story/" + identifier(story_id))

@mcp.tool()
def h3_list_queue():
    """Read generation queue without submitting jobs."""
    return get("/api/generations/")

@mcp.tool()
def h3_get_job(job_id: str):
    """Read one generation job."""
    return get("/api/generations/" + identifier(job_id))

if __name__ == "__main__":
    mcp.run(transport="stdio")
