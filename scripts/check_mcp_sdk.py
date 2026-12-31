"""Optionaler Gegencheck mit externem MCP-Python-Client 1.29. Keine App-Abhängigkeit."""
import asyncio
import sys
import tempfile
from pathlib import Path
from contextlib import closing

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import ai, db


async def run():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"Probelauf mit Leerzeichen"/"demo.sqlite3"
        db.setup(path)
        ctx = {"user": "admin", "role": "admin", "site": "Nord", "member_id": None}
        with closing(db.connect(path)) as c:
            key = ai.handle(c, ctx, "issue", {"rev": 1, "days": 1, "login": "admin"})
            params = StdioServerParameters(command=sys.executable, args=["-B", str(ROOT/"mcp_stdio.py")],
                                           env={"SHAPEMYGYM_DB": str(path), "SHAPEMYGYM_MCP_TOKEN": key["token"]})
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as s:
                    ready = await s.initialize()
                    tools = [t.name for t in (await s.list_tools()).tools]
                    assert set(tools) == set(ai.NAMES) | {ai.SUGGEST}
                    for name in ai.NAMES:
                        out = await s.call_tool(name, {})
                        assert not out.isError and out.structuredContent["tool"] == name
                    ref = {k: out.structuredContent[k] for k in ("ref", "stamp", "tool")}
                    prop = await s.call_tool(ai.SUGGEST, ref)
                    assert prop.structuredContent["status"] == "pending"
                    assert (await s.call_tool("offene_beitraege", {"site": "Sued"})).isError
                    ai.handle(c, ctx, "revoke", {"id": key["id"]})
                    assert (await s.call_tool("studio_status", {})).isError
                    print(f"MCP-Protokoll {ready.protocolVersion}, {len(tools)} Werkzeuge, Freigabe und Sperre geprüft.")


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(run(), 30))
