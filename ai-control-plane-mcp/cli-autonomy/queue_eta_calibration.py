"""ETA-04: retrospective queue-delay evidence, separate from execution ETA.

No prompt or answer export. Dependency release is a measured landmark, never a
prediction made at submission using future completion information. Observed
overlap is a contention proxy, not proof of a specific resource constraint.
"""
from __future__ import annotations
import argparse,collections,json,math,statistics,time
import monitor_adaptive as monitor

def number(x):return type(x) in (float,int) and math.isfinite(x)
def evaluate(rows,dependencies,min_history=5):
    eligible=[];excluded=collections.Counter()
    intervals=[r for r in rows if all(number(r.get(k)) for k in ("created","started","finished")) and r["created"]<=r["started"]<=r["finished"]]
    for r in rows:
        if r.get("status")!="SUCCEEDED":excluded["not_successful"]+=1;continue
        if not all(number(r.get(k)) for k in ("created","started","finished")) or not r["created"]<=r["started"]<=r["finished"]:
            excluded["missing_or_invalid_timestamps"]+=1;continue
        parents=dependencies.get(r["id"],[])
        if any(p.get("status")!="SUCCEEDED" or not number(p.get("finished")) for p in parents):
            excluded["dependency_release_unknown"]+=1;continue
        ready=max([r["created"]]+[p["finished"] for p in parents])
        if ready>r["started"]:excluded["dependency_order_invalid"]+=1;continue
        overlap=sum(x["id"]!=r["id"] and x["started"]<=ready<x["finished"] for x in intervals)
        eligible.append(dict(id=r["id"],workspace=r["workspace"],adapter=r["adapter"],ready=ready,started=r["started"],finished=r["finished"],
            dependency_wait=ready-r["created"],ready_wait=r["started"]-ready,run=r["finished"]-r["started"],overlap=overlap))
    eligible.sort(key=lambda r:(r["ready"],r["id"]))
    history=sorted(eligible,key=lambda r:(r["finished"],r["id"]))
    pools=collections.defaultdict(lambda:collections.deque(maxlen=100));scores=collections.defaultdict(list);cohorts=collections.Counter();i=0
    def key(r):return (r["workspace"],r["adapter"],"observed_overlap" if r["overlap"] else "no_observed_overlap")
    for r in eligible:
        while i<len(history) and history[i]["finished"]<r["ready"]:
            h=history[i];i+=1;pools[key(h)].append(h["ready_wait"])
        k=key(r);cohorts[k]+=1;values=list(pools[k])
        if len(values)<min_history:continue
        point=statistics.median(values);lo=monitor.qtile(values,.1);hi=monitor.qtile(values,.9)
        scores[k].append((abs(point-r["ready_wait"]),lo<=r["ready_wait"]<=hi))
    def stats(k,n):
        s=scores[k]
        return {"workspace":k[0],"adapter":k[1],"contention_proxy":k[2],"eligible":n,"predictions":len(s),
                "mae_seconds":statistics.mean(x[0] for x in s) if s else None,"empirical_coverage":sum(x[1] for x in s)/len(s) if s else None,
                "qualification":"retrospective_only" if len(s)>=20 else "insufficient"}
    return {"eligible":len(eligible),"excluded":dict(excluded),"prediction_count":sum(map(len,scores.values())),
            "median_dependency_wait_seconds":statistics.median(x["dependency_wait"] for x in eligible) if eligible else None,
            "median_ready_to_start_seconds":statistics.median(x["ready_wait"] for x in eligible) if eligible else None,
            "cohorts":[stats(k,n) for k,n in sorted(cohorts.items())],
            "limitations":["Only observed successful jobs and valid timestamps are scored; this is a retrospective proxy, not queue ETA at submission.",
                           "Dependency release is observed at the ready landmark, not predicted from future outcomes.",
                           "Overlap is reconstructed from bounded completed job records; missing or unobserved work can understate contention.",
                           "Watchdog start is a process-start proxy, not an exact scheduler claim timestamp.",
                           "No actual historical CPU/GPU pressure, provider limits, policy transitions or prospective calibration established."]}
def report(path,limit=1000):
    with monitor.readonly(path) as d:
        rows=[dict(x) for x in d.execute("""SELECT j.id,j.workspace,j.adapter,j.status,j.created,j.finished,w.started
         FROM jobs j LEFT JOIN job_watchdog w ON w.job=j.id ORDER BY j.created DESC LIMIT ?""",(limit,))]
        deps=collections.defaultdict(list)
        if "acp_graph_edges" in monitor.tables(d):
            for r in d.execute("""SELECT e.job_id,p.status,p.finished FROM acp_graph_edges e
             JOIN (SELECT id FROM jobs ORDER BY created DESC LIMIT ?) j ON j.id=e.job_id
             LEFT JOIN jobs p ON p.id=e.prerequisite""",(limit,)):
                deps[r["job_id"]].append(dict(r))
        return {"observed":time.time(),"history_limit":limit,**evaluate(rows,deps)}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--config");p.add_argument("--limit",type=int,default=1000);a=p.parse_args()
    if not 10<=a.limit<=5000:p.error("limit must be 10..5000")
    db,_=monitor.dbpath(a.config);print(json.dumps(report(db,a.limit),sort_keys=True))
