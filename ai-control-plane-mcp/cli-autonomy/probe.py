import acp_background
import json,subprocess,sys
from pathlib import Path
p=subprocess.Popen([sys.executable,str(Path(__file__).with_name("bridge.py")),"--config",sys.argv[1],"serve"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding="utf-8",creationflags=acp_background.console_flags())
def rpc(r):
    p.stdin.write(json.dumps(r)+"\n"); p.stdin.flush()
    if "id" in r:
        line=p.stdout.readline()
        if not line: raise RuntimeError("No MCP response")
        return json.loads(line)
try:
    r=rpc({"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"local-probe","version":"1"}}})
    assert "result" in r,r
    rpc({"jsonrpc":"2.0","method":"notifications/initialized"})
    r=rpc({"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}})
    names={t["name"] for t in r["result"]["tools"]}
    assert {"agent_submit","agent_info","server_info","request_action","execute_action","research_grants","research_read","research_write","research_binance_spec","research_process_self","research_monitor","research_log_tail","research_checkpoint_status","research_capabilities","agent_submit_graph","agent_graph_status","agent_scheduler_snapshot"}<=names and len(names) in (42,45,47,49,50,52,54,55,56,57,60,61,62,63,64,65),names
    # Verify the actual legacy gateway route, not only the local worker catalog.
    gateway=rpc({"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"server_info","arguments":{}}}).get("result",{})
    assert not gateway.get("isError"),"gateway server_info failed"
    info=gateway.get("structuredContent") or json.loads(gateway["content"][0]["text"])
    assert info.get("name")=="ai-control-plane-mcp" and info.get("version") and int(info.get("tools",0))>0,"gateway identity invalid"
    print("GATEWAY_RPC=PASS")
    r=rpc({"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"agent_info","arguments":{}}})
    assert not r["result"].get("isError"),r
    r=rpc({"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"research_grants","arguments":{}}})
    assert not r["result"].get("isError"),r
    if len(names)>=45: assert {"research_wsl_log_tail","research_wsl_checkpoint","research_wsl_resources"}<=names
    if len(names)>=47: assert {"research_wsl_offline_run","research_wsl_download"}<=names
    r=rpc({"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"agent_scheduler_snapshot","arguments":{}}})
    assert not r["result"].get("isError"),r
    batch_names={"batch_submit","batch_status","batch_wait","batch_results","batch_ack"}
    assert not (names & batch_names) or batch_names<=names,names
    ui_names={"batch_watch","batch_ui_claim"}
    assert not (names & ui_names) or ui_names<=names,names
    combined_names={"batch_preflight","batch_delivery_status","batch_submit_watch"}
    assert not (names & combined_names) or (combined_names<=names and ui_names<=names),names
    if len(names) in (60,61,62,63,64,65): assert combined_names<=names,names
    if len(names) in (61,62,63,64,65): assert "batch_ui_poll" in names,names
    if len(names) in (62,63,64,65): assert "batch_submit_timing_probe" in names,names
    if len(names)==63: assert "batch_submit_project_pilot" in names,names
    if len(names)==64: assert ({"batch_submit_project_pilot_v2","batch_project_pilot_evidence"}<=names or {"batch_submit_project_pilot_v3","batch_project_pilot_evidence_v3"}<=names or {"batch_submit_project_pilot_v4","batch_project_pilot_evidence_v4"}<=names or {"batch_submit_project_pilot_v5","batch_project_pilot_evidence_v5"}<=names),names
    if len(names)==65: assert ({"batch_submit_project_pilot_v6","batch_project_pilot_evidence_v6","batch_project_pilot_review_v6"}<=names or {"batch_submit_project_pilot_v7","batch_project_pilot_evidence_v7","batch_project_pilot_review_v7"}<=names),names
    print("MCP_DISCOVERY_PASS:",len(names))
finally:
    p.stdin.close()
    try:p.wait(timeout=5)
    except subprocess.TimeoutExpired:p.kill()
