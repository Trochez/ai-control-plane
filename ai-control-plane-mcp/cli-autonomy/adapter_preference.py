"""Preferred routing, circuit-aware failover, no automatic replay."""
import re
import adaptive_safety

def preferred(q,d):
    row=d.execute("SELECT value FROM meta WHERE key='preferred_adapter'").fetchone()
    name=row[0] if row else q.c.get("preferred_adapter")
    return name if name in q.c["adapters"] else None

def provider_failure(error):
    return bool(re.search(r"(?i)(rate.limit.exceeded|rate.limit.error|model_cooldown|upstream error:\s*429|provider unavailable)",error or ""))

def healthy_for_admission(q,d,name):
    return q.available(name) and (not q.policy.is_adaptive() or adaptive_safety.eligible(d,name))

def choose(q,d,requested=None):
    """Only local selection/preference determines which explicit adapter may be requested.
    A circuit-ready preferred adapter is a recovery candidate, not a proven healthy provider.
    """
    primary=preferred(q,d);active=q.active(d)
    if not primary:return None
    if requested and requested not in (primary,active):raise ValueError("CLI not selected locally")
    if requested and q.available(requested):return requested
    order=list(dict.fromkeys([primary,active,*q.c["adapters"]]))
    for n in order:
        if healthy_for_admission(q,d,n):return n
    # If every executable is cooling, enqueue on a configured executable and let
    # admission enforce the persisted circuit. Never run a duplicate turn.
    return next((n for n in order if q.available(n)),None)

def reconcile_idle(q,d):
    primary=preferred(q,d)
    if not primary:return
    if d.execute("SELECT 1 FROM jobs WHERE status IN ('QUEUED','RUNNING') LIMIT 1").fetchone():return
    if healthy_for_admission(q,d,primary):
        q.change(d,primary,"preferred CLI ready for next admission; recovery probe if cooling circuit expired")
