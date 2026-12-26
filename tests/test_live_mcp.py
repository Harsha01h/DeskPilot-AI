"""Run explicitly in Docker with RUN_LIVE_TESTS=1. No model calls or ticket writes."""
import os
import pytest
pytestmark=pytest.mark.skipif(os.getenv('RUN_LIVE_TESTS')!='1',reason='Requires running PostgreSQL/MCP')

def test_live_leave_and_department():
    from deskpilot.mcp_client import MCPClient
    m=MCPClient()
    assert m.call('get_leave_balance')=={'found':True,'annual':20,'used':8,'remaining':12}
    assert m.call('get_department')=={'found':True,'department':'Engineering'}

def test_live_mcp_server_authorization():
    import asyncio
    from deskpilot.mcp_client import _call
    with pytest.raises(RuntimeError):
        asyncio.run(_call('get_leave_balance',{'employee_id':'E103'}))

def test_mcp_no_unrestricted_sql():
    from deskpilot.mcp_client import MCPClient
    with pytest.raises(ValueError): MCPClient().call('run_sql',query='SELECT 1')


def test_live_ticket_dashboard():
    import asyncio
    from deskpilot.mcp_client import MCPClient, _call
    from deskpilot.tickets import list_recent
    assert isinstance(list_recent(MCPClient()), list)
    with pytest.raises(RuntimeError):
        asyncio.run(_call('list_tickets', {'employee_id':'E103'}))
