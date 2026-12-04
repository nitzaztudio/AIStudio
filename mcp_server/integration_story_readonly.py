"""Live MCP stdio integration: only read calls, no writes or GPU jobs."""
import asyncio
import sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    params=StdioServerParameters(command=sys.executable,args=[str(Path(__file__).with_name("story_director_server.py"))])
    async with stdio_client(params) as (reader,writer):
        async with ClientSession(reader,writer) as session:
            await session.initialize()
            tools=await session.list_tools()
            names={t.name for t in tools.tools}
            expected={"h3_story_get","h3_story_create","h3_story_edit_shot","h3_story_add_item","h3_story_validate","h3_story_list_jobs","h3_story_write","h3_story_cancel_job","h3_story_list","h3_story_review_shot"}
            if names!=expected:
                raise RuntimeError(f"Unexpected tools: {names}")
            result=await session.call_tool("h3_story_list",{})
            if result.isError:
                raise RuntimeError("Story list failed")
            print("PASS: stdio handshake, 10 tools, live story list. No writes.")
if __name__=="__main__":
    asyncio.run(main())
