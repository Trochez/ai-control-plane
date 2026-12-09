"""Opt-in plan reporting for ordinary ACP jobs, never semantic success.

The original prompt remains persisted unchanged. The requester may explicitly
opt into telemetry, or the local operator may enable it for named workspaces.
No extra execution capabilities are granted; restrictions in the original task
take precedence. The existing job-local progress reporter keeps the denominator
fixed and counters monotonic.
"""
import time,os,sys,shlex
from pathlib import Path
import adaptive_lifecycle

PROTOCOL="plan-v1:"
INSTRUCTION=(
    "\n\n[ACP optional progress telemetry; original task constraints take precedence]\n"
    "If the task permits tool use and has a meaningful fixed set of deliverables, "
    "determine that set before execution. Use the existing job-local progress reporter "
    "(ACP_PROGRESS_REPORTER, ACP_PROGRESS_FILE and ACP_JOB_ID environment variables). "
    "Call the reporter with --completed 0 --total N --unit planned_tasks --phase planning "
    "and update --completed only after each actual deliverable is completed. "
    "Keep N and unit unchanged; do not count tool calls, time, attempts or invented work. "
    "If the plan changes materially, the task forbids tools, or reporting is unavailable, "
    "omit further telemetry. Never add side effects, alter requested output, or report "
    "completion solely to fill the monitor. Do not print telemetry in the final answer. "
    "A failed reporting call is not a reason to retry indefinitely."
)
def workspaces(c):
    raw=c.get("progress_plan_workspaces",[])
    if not isinstance(raw,list) or any(not isinstance(x,str) or x not in c["workspaces"] for x in raw) or len(set(raw))!=len(raw):
        raise ValueError("Invalid progress_plan_workspaces")
    return frozenset(raw)

def requested(c,workspace,flag):
    if flag is not None and type(flag) is not bool:raise ValueError("progress_plan must be boolean")
    return workspace in workspaces(c) if flag is None else flag

def migrate(d):
    d.execute("CREATE TABLE IF NOT EXISTS acp_progress_plan(job_id TEXT PRIMARY KEY, mode TEXT NOT NULL CHECK(mode='reported-plan-v1'))")

def heartbeat(d,stamp):
    d.execute("INSERT OR REPLACE INTO meta VALUES('progress_plan_protocol',?)",(PROTOCOL+stamp,))

def register(d,job,version):
    hb=d.execute("SELECT value FROM meta WHERE key='heartbeat'").fetchone()
    cap=d.execute("SELECT value FROM meta WHERE key='progress_plan_protocol'").fetchone()
    owner=d.execute("SELECT value FROM meta WHERE key='worker_identity'").fetchone()
    if not hb or not cap or cap[0]!=PROTOCOL+hb[0] or not 0<=time.time()-float(hb[0])<15 or not owner:
        raise ValueError("Progress-plan compatible worker required")
    import json
    p=adaptive_lifecycle.worker_identity(json.loads(owner[0]))
    if not p or not p.get("verified") or p.get("version")!=version or p.get("observed")!=float(hb[0]):
        raise ValueError("Progress-plan verified worker required")
    d.execute("INSERT INTO acp_progress_plan VALUES(?,'reported-plan-v1')",(job,))

def active(d,job):
    # Older schema remains readable by a fresh monitor.
    if not d.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='acp_progress_plan'").fetchone():return False
    return bool(d.execute("SELECT 1 FROM acp_progress_plan WHERE job_id=?",(job,)).fetchone())

def command_examples():
    reporter=str(Path(__file__).resolve().with_name("acp_unit_progress.py"))
    args=[sys.executable,"-B",reporter,"--completed","K","--total","N","--unit","planned_tasks","--phase","work"]
    if os.name=="nt":
        ps="& "+" ".join("'"+a.replace("'","''")+"'" if i in (0,2) else a for i,a in enumerate(args))
        if any(any(ch in a for ch in '%!^&|<>"') for a in (args[0],args[2])):
            return "PowerShell: "+ps
        cmd=" ".join('"'+a+'"' if i in (0,2) else a for i,a in enumerate(args))
        return "PowerShell: "+ps+"\ncmd.exe: "+cmd
    return "POSIX shell: "+shlex.join(args)

def instrument(job,enabled):
    if not enabled:return job
    return dict(job,prompt=job["prompt"]+INSTRUCTION+
        "\nIf local command execution is permitted, actually invoke the following local reporter, not a remote notebook. "
        "Replace K with the count already completed (start at 0) and N with the fixed total; keep phase 'work'. "
        "Use the command matching the local shell. If the reporter fails or is prohibited, continue the original task without it.\n"+
        command_examples())
