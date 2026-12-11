"""Client-side policy for read-only MCP calls; no write replay."""
import time
from dataclasses import dataclass

READ_ONLY=frozenset({"agent_info","agent_scheduler_snapshot","agent_status","agent_result","agent_graph_status","agent_list_jobs","batch_status","batch_results","list_roots","read_file","file_metadata","git_status"})
INIT_ERROR="MCP server is not initialized; send initialize and notifications/initialized before operational requests"

def transient(exc):
    msg=str(exc)
    if any(x in msg.lower() for x in ("safety","approval","permission","forbidden","unauthorized","rate limit","429","policy","human verification")):
        return False
    return INIT_ERROR in msg

def read_with_retry(call, name, args, *, sleep=time.sleep, audit=lambda event:None):
    if name not in READ_ONLY:
        raise ValueError("Not an explicitly allowlisted read-only tool")
    for attempt in range(1,4):
        try:
            value=call(name,dict(args))
            audit({"tool":name,"attempt":attempt,"status":"OK"})
            return value
        except Exception as exc:
            retry=transient(exc) and attempt<3
            audit({"tool":name,"attempt":attempt,"status":"RETRY_INIT" if retry else "FAILED"})
            if not retry:raise
            sleep((0.5,1.5)[attempt-1])

@dataclass(frozen=True)
class Reconciliation:
    decision:str
    existing_id:str|None=None

def reconcile_write(*, key, fingerprint, authoritative_record):
    """No resubmission: a missing/uncertain record is not proof of nonexecution."""
    if not key or not fingerprint:raise ValueError("Stable key and request fingerprint required")
    if authoritative_record is None:
        return Reconciliation("UNKNOWN_STOP")
    if authoritative_record.get("key")!=key or authoritative_record.get("fingerprint")!=fingerprint:
        return Reconciliation("CONFLICT_STOP")
    identifier=authoritative_record.get("id")
    if not isinstance(identifier,str) or not identifier:
        return Reconciliation("UNKNOWN_STOP")
    return Reconciliation("RECOVER_EXISTING",identifier)
