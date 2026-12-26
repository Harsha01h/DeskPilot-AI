"""Use the real MCP protocol over a private child process, not direct SQL."""
import asyncio
import json
import os
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from .config import ROOT, DEMO_EMPLOYEE

ALLOWED = {'get_leave_balance','get_department','create_ticket','list_tickets'}

async def _call(name, arguments):
    if name not in ALLOWED:
        raise ValueError('Tool not allowed')
    # Do not pass the model API key or the entire parent environment to MCP.
    child_env = {key:os.environ[key] for key in ['DATABASE_URL','PGHOST','PGPORT','PGDATABASE','PGUSER','PGPASSWORD','PGSSLMODE'] if key in os.environ}
    params = StdioServerParameters(command=sys.executable,args=['-m','deskpilot.mcp_server'],env=child_env,cwd=str(ROOT))
    async with asyncio.timeout(20):
        async with stdio_client(params) as (read,write):
            async with ClientSession(read,write) as session:
                await session.initialize()
                result = await session.call_tool(name,arguments=arguments)
    # Interpret the tool response only after the MCP task groups have closed.
    if result.isError:
        raise RuntimeError('MCP tool failed')
    structured = getattr(result,'structuredContent',None)
    if isinstance(structured,dict):
        if set(structured)=={"result"} and isinstance(structured["result"],dict):
            return structured["result"]
        return structured
    for item in result.content:
        if item.type == 'text':
            parsed = json.loads(item.text)
            if isinstance(parsed,dict):
                return parsed
    raise ValueError('Invalid MCP result')

class MCPClient:
    def call(self, name, **kwargs):
        if 'employee_id' in kwargs:
            raise ValueError('Identity must not come from a caller')
        return asyncio.run(_call(name, {'employee_id':DEMO_EMPLOYEE, **kwargs}))
