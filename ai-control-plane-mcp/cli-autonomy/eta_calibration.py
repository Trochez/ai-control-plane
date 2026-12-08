"""Chronological, read-only ETA backtest. No prompt, output, or secret export.

Scores the existing conditional median / empirical p10-p90 estimator against
actual successful durations, separately for exact prompts and coarse cohorts.
This is retrospective validation, not evidence of future predictive coverage.
"""
from __future__ import annotations
import argparse, collections, hashlib, json, math, sqlite3, statistics, time
from pathlib import Path
import monitor_adaptive as monitor

def evaluate(rows, min_history=5, max_history=100):
    """Use only jobs finished BEFORE the forecast observation.
    Evaluate at actual launch and at a landmark 60s after launch, if still running.
    The landmark is fixed ex ante, not selected using the eventual duration.
    """
    eligible=[]
    for r in rows:
        if r.get("status")!="SUCCEEDED":continue
        start=r.get("started");end=r.get("finished")
        if type(start) not in (float,int) or type(end) not in (float,int) or not math.isfinite(start) or not math.isfinite(end) or end<=start:continue
        eligible.append(r)
    eligible.sort(key=lambda r:(r["started"],r["id"]))
    history=sorted(eligible,key=lambda r:(r["finished"],r["id"]))
    result={}
    for exact in (True,False):
        for age in (0,60):
            label=("exact_prompt" if exact else "workspace_adapter")+("_at_launch" if not age else "_at_60s")
            scores=[];skipped=0;possible=0;finished_before=0;groups=collections.defaultdict(list)
            pointer=0;pool=collections.defaultdict(lambda:collections.deque(maxlen=max_history))
            def key(r):return (r["workspace"],r["adapter"],r["signature"] if exact else None)
            for r in eligible:
                actual=r["finished"]-r["started"]-age
                if actual<=0:finished_before+=1;continue
                possible+=1;asof=r["started"]+age
                while pointer<len(history) and history[pointer]["finished"]<asof:
                    h=history[pointer];pointer+=1;pool[key(h)].append(h["finished"]-h["started"])
                values=list(pool[key(r)])
                tail=[v-age for v in values if v>age]
                if len(values)<min_history or len(tail)<3:skipped+=1;continue
                point=statistics.median(tail);lo=monitor.qtile(tail,.1);hi=monitor.qtile(tail,.9)
                e={"absolute_error":abs(point-actual),"relative_error":abs(point-actual)/actual,
                   "covered":lo<=actual<=hi,"signed_error":point-actual}
                scores.append(e);groups[(r["workspace"],r["adapter"])].append(e)
            def metrics(s):
                if not s:return {"predictions":0,"mae_seconds":None,"median_absolute_error_seconds":None,"median_absolute_percentage_error":None,"empirical_coverage":None,"mean_bias_seconds":None}
                return {"predictions":len(s),"mae_seconds":statistics.mean(x["absolute_error"] for x in s),
                    "median_absolute_error_seconds":statistics.median(x["absolute_error"] for x in s),
                    "median_absolute_percentage_error":100*statistics.median(x["relative_error"] for x in s),
                    "empirical_coverage":sum(x["covered"] for x in s)/len(s),
                    "mean_bias_seconds":statistics.mean(x["signed_error"] for x in s)}
            result[label]={**metrics(scores),"eligible":possible,"insufficient_history":skipped,"finished_before_landmark":finished_before,
              "prediction_availability":len(scores)/possible if possible else None,
              "cohorts":[{"workspace":k[0],"adapter":k[1],**metrics(v)} for k,v in sorted(groups.items())],
              "qualification":"insufficient" if len(scores)<20 else "retrospective_only"}
    return {"successful_measured_jobs":len(eligible),"models":result,"limitations":["Successful observed durations only; failed or interrupted workloads are not scored as completions.","Coarse cohorts can mix unrelated tasks and models.","Empirical 10–90% range is not a guaranteed prediction interval.","No queue-delay, future data or current jobs are used as completed outcomes."]}

def report(path,limit=1000):
    with monitor.readonly(path) as d:
        r=[dict(x) for x in d.execute("""SELECT j.id,j.workspace,j.adapter,j.status,j.prompt,j.finished,w.started
        FROM jobs j JOIN job_watchdog w ON w.job=j.id WHERE j.status='SUCCEEDED' AND j.finished>w.started
        ORDER BY j.finished DESC LIMIT ?""",(limit,))]
        for x in r:x["signature"]=hashlib.sha256(x.pop("prompt").encode()).hexdigest()
        return {"observed":time.time(),"history_limit":limit,**evaluate(r)}

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--config");a.add_argument("--limit",type=int,default=1000);args=a.parse_args()
    if not 10<=args.limit<=10000:a.error("limit must be 10..10000")
    p,_=monitor.dbpath(args.config);print(json.dumps(report(p,args.limit),ensure_ascii=True))
