"""Phase 3 integration: local stdio, temporary SQLite, no live generation."""
import asyncio
import sys
import tempfile
import shutil
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    root=Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as tmp:
        dest=Path(tmp)
        for name in ("api_client.py","generation_preview_server.py","generation_journal.py","generation_review_server.py","generation_mock_submit.py"):
            shutil.copy2(root/name,dest/name)
        # Import isolated copies in a separate process for approval and mock tests.
        params=StdioServerParameters(command=sys.executable,args=[str(dest/"generation_review_server.py")])
        async with stdio_client(params) as (reader,writer):
            async with ClientSession(reader,writer) as session:
                await session.initialize()
                names={t.name for t in (await session.list_tools()).tools}
                expected={"h3_generation_preview","h3_generation_list_queue","h3_generation_get_status","h3_generation_check_comfyui","h3_generation_stage","h3_generation_review_status"}
                if names!=expected:
                    raise RuntimeError("Unexpected MCP tools")
                result=await session.call_tool("h3_generation_stage",{"prompt":"Offline integration test"})
                if result.isError:
                    raise RuntimeError("Stage failed")
                import sqlite3
                from contextlib import closing
                with closing(sqlite3.connect(dest/"generation_journal.sqlite3")) as con:
                    rows=con.execute("SELECT id,digest,state FROM drafts").fetchall()
                if len(rows)!=1 or rows[0][2]!="PENDING_REVIEW":
                    raise RuntimeError("Unexpected journal state")
                status=await session.call_tool("h3_generation_review_status",{"draft_id":rows[0][0]})
                if status.isError:
                    raise RuntimeError("Status failed")
        import subprocess
        code="from generation_journal import review; from generation_mock_submit import submit_mock; import sys; i,d=sys.argv[1:]; review(i,d,'APPROVED'); a=submit_mock(i,d); b=submit_mock(i,d); assert a['job_id']==b['job_id'] and b['reused'] and not a['submitted']"
        subprocess.run([sys.executable,"-c",code,rows[0][0],rows[0][1]],cwd=dest,check=True,timeout=30)
        print("PASS: six MCP tools, isolated journal, mock approval and duplicate submission. No real generation.")
if __name__=="__main__":
    asyncio.run(main())
