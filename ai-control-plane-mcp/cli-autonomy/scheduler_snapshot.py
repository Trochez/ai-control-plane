"""Read-only scheduler snapshot; no job submission, policy changes or host commands."""
from __future__ import annotations
import json,time
import adaptive_schema,adaptive_safety,provider_groups
import monitor_adaptive as monitor
import worktree_monitor

def snapshot(q,workspace=None):
    if workspace is not None and workspace not in q.c["workspaces"]:raise ValueError("Unknown workspace")
    now=time.time()
    s=monitor.snapshot(q.path,now,workspace=workspace)
    info=q.info()
    result={"observed":now,"worker":info["worker_identity"],"worker_alive":info["worker_alive"],
      "mode":info["scheduler_mode"],"maximum":info["max_workers"],"preferred_adapter":info["preferred_adapter"],
      "active_adapter":info["default_adapter"],"running":info["running"],"pending":info["pending"],
      "runtime":info["scheduler_runtime"],"provider_groups":info.get("provider_groups",{"basis":"unavailable_on_legacy_proxy"}),"graphs":[],"jobs":[]}
    runtime=info["scheduler_runtime"]
    with monitor.readonly(q.path) as d:
        result["reservations"]=adaptive_schema.active_reservations(d)
        result["worktree_custody"]=worktree_monitor.read(d,q.c)
        for j in s["selected"]:
            reasons=[]
            if j["status"]=="QUEUED":
                if not info["worker_alive"]:reasons.append("worker_unverified")
                if j["workspace"] in s["blocked"]:reasons.append("recovery_required")
                if j["deps"]:reasons.append("dependencies_not_succeeded")
                wt_reason=worktree_monitor.reason(result["worktree_custody"],j)
                if wt_reason:reasons.append(wt_reason)
                elif any(x["status"]=="RUNNING" and x["workspace"]==j["workspace"] for x in s["active"]):reasons.append("workspace_busy")
                if j.get("not_before") and j["not_before"]>now:reasons.append("retry_backoff")
                if j["backoff"].get("until_ts",0)>now or j["backoff"].get("probe_job"):reasons.append("provider_circuit")
                if adaptive_safety.conflict(d,q.resource_declarations.get(j["workspace"],{})):reasons.append("declared_resource_conflict")
                if 0<=now-runtime.get("observed",0)<15 and runtime.get("reason")=="invalid_policy":reasons.append("invalid_policy")
                if j["adapter"]=="acp-recoverable-v1":
                    import recovery_controller
                    if not recovery_controller.enabled(q.c):reasons.append("recovery_profile_disabled")
                elif not q.available(j["adapter"]):reasons.append("adapter_unavailable")
                if not provider_groups.eligible(d,getattr(q,"provider_groups",{}),j["adapter"]):reasons.append("declared_provider_group_full")
                if not q.policy.is_adaptive() and info["running"]>=q.policy.workers:reasons.append("fixed_capacity")
                if not reasons:reasons.append("awaiting_admission_reason_not_verified")
            u=j["units"]
            reported=monitor.unit_eta(u,now) if u else None
            eta=reported or j["eta"]
            row={k:j.get(k) for k in ("id","workspace","adapter","status","phase","started","created","observed","watchdog","steps","idle_seconds","checkpoints","graph_id","node_name")}
            row["queue_reasons"]=reasons
            row["worktree"]=next((x for x in result["worktree_custody"]["leases"] if x["job"]==j["id"]),None)
            row["unmet_dependencies"]=j["deps"]
            row["reported_units"]={k:v for k,v in u.items() if k!="samples"} if u else None
            row["remaining_seconds"]={"central":eta[0],"low":eta[1],"high":eta[2],"samples":eta[3],"basis":"workload_reported_units" if reported else j["eta_basis"],"confidence":"low_uncalibrated"} if eta else None
            if row["remaining_seconds"] and not reported:row["remaining_seconds"]["retrospective_validation"]=j.get("eta_quality")
            row["stop_request"]=j["stop"] or None
            row["watchdog_diagnostic"]=j["diagnostic"] or None
            if j["status"]=="RUNNING":
                p=monitor.sample(j)
                row["process"]={"pid":p["pid"],"born":p["born"],"identity_strict":p["strict"],"status":p["root_status"],"children":len(p["members"])-1,"rss_bytes":p["rss"],"connections":p["net"]} if p else None
            result["jobs"].append(row)
    for g in s["graphs"].values():
        result["graphs"].append({"id":g["id"],"total":g["total"],"succeeded":g["counts"]["SUCCEEDED"],"counts":dict(g["counts"]),"dependency_serialization_bound_seconds":g["estimate"],"observed_rate_projection":g["rate"],"external_dependencies":g["external"]})
    return result
