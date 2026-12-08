"""ACP live monitor (read-only). No commands, job submission, DB writes or process control."""
import argparse
from contextlib import closing
from collections import Counter, defaultdict
import datetime as dt
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import statistics
import sys
import time

PROJECT="acp-adaptive-scheduler-20261208"
FIRST="854c0aff-a86a-479f-9f3e-3a5e024194e1"
ROOT=Path(__file__).resolve().parent/PROJECT
if not ROOT.exists() and (Path(__file__).resolve().parent/"bridge.py").is_file():ROOT=Path(__file__).resolve().parents[2]
FINAL={"SUCCEEDED","FAILED","TIMED_OUT","INTERRUPTED","CANCELLED","BLOCKED"}

def elapsed(sec):
    if sec is None or not math.isfinite(sec): return "N/D"
    s=max(0,int(sec)); h,s=divmod(s,3600); m,s=divmod(s,60)
    return f"{h:02}:{m:02}:{s:02}"

def stamp(sec):
    return dt.datetime.fromtimestamp(sec).strftime("%Y-%m-%d %H:%M:%S") if sec else "N/D"

def bar(n,total,width=20):
    if not total or total<0:return "["+"?"*width+"]"
    filled=round(width*min(1,max(0,n/total)))
    return "["+"#"*filled+"-"*(width-filled)+"]"

def quantile(values,p):
    v=sorted(values);k=(len(v)-1)*p;i=int(k)
    return v[i]+(v[min(i+1,len(v)-1)]-v[i])*(k-i)

def eta_estimate(job,wd,history,now):
    """Conditional historical residual; same workspace and CLI, not guaranteed similar task.
    Never treat tool-event count or package count as effort. No extrapolated fake percent."""
    if job["status"]=="SUCCEEDED":return (0,0,0,"completado",0)
    if job["status"]!="RUNNING":return None
    same=[x for x in history if x["workspace"]==job["workspace"] and x["adapter"]==job["adapter"] and x["id"]!=job["id"]]
    measured=[x["finished"]-x["started"] for x in same if x.get("started") and x["finished"]>x["started"]]
    if wd and wd.get("started") and len(measured)>=5:
        values=measured;age=max(0,now-wd["started"]);basis="ejecucion real"
    else:
        values=[x["finished"]-x["created"] for x in same if x["finished"]>x["created"]]
        age=max(0,now-(wd.get("started") if wd and wd.get("started") else job["created"]));basis="proxy: historico incluye cola; edad desde "+("inicio real" if wd and wd.get("started") else "envio")
    if len(values)<5:return None
    tail=[v-age for v in values if v>age]
    if len(tail)<3:return None
    return (statistics.median(tail),quantile(tail,.1),quantile(tail,.9),basis,len(tail))

def database(config=None):
    default=(Path(os.environ["LOCALAPPDATA"])/"ACP-CLI-Autonomy-v2"/"config.json") if os.name=="nt" else (Path.home()/".config"/"acp-cli-autonomy"/"config.json")
    path=Path(config or os.environ.get("ACP_CONFIG") or default)
    c=json.loads(path.read_text(encoding="utf-8-sig"))
    return Path(c["state_dir"])/"jobs-v2.sqlite3",c

def snapshot(db):
    with sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True,timeout=3) as conn:
        conn.row_factory=sqlite3.Row;conn.execute("PRAGMA query_only=ON");conn.execute("BEGIN")
        cols="id,workspace,adapter,status,created,finished,code,session,CASE WHEN workspace='ai_control_plane' AND (id=? OR lower(idem) LIKE 'acp-adaptive-%' OR instr(lower(prompt),?)>0) THEN 1 ELSE 0 END AS project"
        args=(FIRST,PROJECT)
        active=[dict(r) for r in conn.execute("SELECT "+cols+" FROM jobs WHERE status IN ('RUNNING','QUEUED') ORDER BY created",args)]
        recent=[dict(r) for r in conn.execute("SELECT "+cols+" FROM jobs WHERE status NOT IN ('RUNNING','QUEUED') ORDER BY created DESC LIMIT 150",args)]
        groups=[dict(r) for r in conn.execute("SELECT workspace,status,count(*) AS n FROM jobs GROUP BY workspace,status")]
        meta=dict(conn.execute("SELECT key,value FROM meta WHERE key IN ('heartbeat','watchdog_mode','adaptive_runtime','worker_identity')"))
        blocked={r[0] for r in conn.execute("SELECT DISTINCT workspace FROM jobs WHERE status IN ('INTERRUPTED','TIMED_OUT') AND id NOT IN (SELECT job FROM recovery)")}
        wd={};history=[]
        has_wd=conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='job_watchdog'").fetchone()
        if has_wd:
            wd={r["job"]:dict(r) for r in conn.execute("SELECT job,pid,started,last_progress,steps,idle_seconds,state,observed FROM job_watchdog WHERE job IN (SELECT id FROM jobs WHERE status='RUNNING') OR job IN (SELECT id FROM jobs ORDER BY created DESC LIMIT 150)")}
        join=" LEFT JOIN job_watchdog w ON w.job=j.id" if has_wd else ""
        start="w.started" if has_wd else "NULL"
        history=[dict(r) for r in conn.execute("SELECT j.id,j.workspace,j.adapter,j.created,j.finished,"+start+" AS started FROM jobs j"+join+" WHERE j.status='SUCCEEDED' AND j.finished IS NOT NULL ORDER BY j.finished DESC LIMIT 500")]
        conn.rollback()
    return active,recent,groups,meta,blocked,wd,history

def backlog():
    p=ROOT/"ADAPTIVE-DELIVERY-BACKLOG.md"
    if not p.is_file():return [],None
    items=[]
    for line in p.read_text(encoding="utf-8-sig").splitlines():
        m=re.match(r"^\s*([A-F]\d{2})\s+(.+?)\s+\[([^\]]+)\]\s*$",line)
        if m:items.append((m[1],m[2],m[3]))
    return items,p.stat().st_mtime

def process_sample(w,ps=None):
    """Validate PID against launch time; descendants are OS processes, not agents."""
    if not w or not w.get("pid") or not w.get("started"):return None
    try:
        if ps is None:import psutil as ps
        p=ps.Process(w["pid"])
        if not p.is_running() or abs(p.create_time()-w["started"])>10:return None
        children=p.children(recursive=True)
        ram=0;cpu=0;read=0;written=0;count=0;io_known=True
        for x in [p]+children:
            try:
                mem=x.memory_info();times=x.cpu_times()
                ram+=mem.rss;cpu+=times.user+times.system;count+=1
                try:
                    io=x.io_counters();read+=io.read_bytes;written+=io.write_bytes
                except (AttributeError,ps.Error,OSError):io_known=False
            except (ps.Error,OSError):return None
        return {"pid":p.pid,"children":len(children),"processes":count,"ram":ram,
                "cpu_seconds":cpu,"read":read if io_known else None,"written":written if io_known else None}
    except (ImportError,OSError,ValueError):return None
    except Exception:return None

def selected_jobs(active,recent,job_id=None,workspace=None,all_jobs=False):
    rows=active+recent
    if job_id:return [j for j in rows if j["id"]==job_id]
    if workspace:return [j for j in rows if j["workspace"]==workspace]
    if all_jobs:return rows
    return [j for j in rows if j["project"]]

def render(db,c,previous,job_id=None,workspace=None,all_jobs=False,details=False,no_plan=False):
    now=time.time()
    active,recent,groups,meta,blocked,wd,history=snapshot(db)
    running=[j for j in active if j["status"]=="RUNNING"]
    queued=[j for j in active if j["status"]=="QUEUED"]
    policy=c.get("adaptive_scheduler",c.get("workers"))
    adaptive=isinstance(policy,dict)
    runtime=json.loads(meta.get("adaptive_runtime","{}")) if adaptive else {}
    fresh=bool(runtime and 0<=now-runtime.get("observed",0)<15)
    cap=runtime.get("target") if fresh else None if adaptive else policy
    timeout=c.get("timeout_seconds",1800)
    hb=float(meta.get("heartbeat",0))
    alive=bool(hb and 0<=now-hb<15)
    samples={j["id"]:process_sample(wd.get(j["id"])) for j in running}
    identity=json.loads(meta.get("worker_identity","null"))
    if identity:
        try:
            import psutil
            p=psutil.Process(identity["pid"])
            alive=alive and p.is_running() and p.create_time()==identity["born"]
        except Exception:alive=False
    print("="*106)
    print("ACP LIVE MONITOR V4 | "+stamp(now)+" | SOLO LECTURA | Ctrl+C: cerrar")
    print(f"Worker supervisor: {'ACTIVO' if alive else 'NO VERIFICADO'} | Heartbeat: {elapsed(now-hb if hb else None)} | Watchdog: {meta.get('watchdog_mode','N/D')}")
    if identity:print(f"Worker version: {identity.get('version','N/D')} | PID: {identity.get('pid','N/D')} | Identidad: {'VERIFICADA' if alive else 'NO VERIFICADA'}")
    print(f"Slots ocupados: {len(running)}/{cap if cap is not None else 'N/D'} {bar(len(running),cap if type(cap) is int else None)} | Cola: {len(queued)} | Workspaces bloqueados: {len(blocked)}")
    if adaptive:
        print(f"Scheduler: ADAPTATIVO | Maximo fijo: {policy.get('maximum') if policy.get('maximum') is not None else 'NINGUNO'} | Objetivo dinamico: {cap if fresh else 'N/D'} | Holgura adicional: {runtime.get('headroom','N/D') if fresh and runtime.get('reason') not in ('idle_no_demand','draining') else 'N/D'} | Motivo: {runtime.get('reason','N/D') if fresh else 'telemetria no vigente'}")
        print("El objetivo dinamico no es un limite fijo; las admisiones se recalculan segun recursos y exclusiones.")
    try:
        import psutil
        mem=psutil.virtual_memory()
        print(f"Host CPU: {psutil.cpu_percent(interval=.15):.1f}% | RAM: {mem.percent:.1f}% | Disponible: {mem.available/1024**3:.2f} GiB")
    except (ImportError,OSError):print("Host CPU/RAM: N/D")
    print("\nESTADO POR WORKSPACE / PROCESO")
    print(f"{'Workspace':<20} {'Estado':<14} {'Workers':>8} {'CLI vivos':>10} {'Hijos SO':>10} {'Cola':>6} {'OK hist.':>9} {'Fallo hist.':>11}")
    stats=defaultdict(Counter)
    for g in groups:stats[g["workspace"]][g["status"]]=g["n"]
    for name in sorted(set(c.get("workspaces",{}))|set(stats)):
        rr=[j for j in running if j["workspace"]==name]
        ss=[samples[j["id"]] for j in rr]
        nlive=sum(s is not None for s in ss)
        children=str(sum(s["children"] for s in ss if s)) if nlive==len(rr) else "N/D"
        state="BLOQUEADO" if name in blocked else "EJECUTANDO" if rr else "EN COLA" if stats[name]["QUEUED"] else "SIN ACTIVOS"
        failures=sum(stats[name][x] for x in ("FAILED","TIMED_OUT","INTERRUPTED"))
        print(f"{name:<20} {state:<14} {len(rr):>8} {str(nlive)+'/'+str(len(rr)):>10} {children:>10} {stats[name]['QUEUED']:>6} {stats[name]['SUCCEEDED']:>9} {failures:>11}")
    matched=selected_jobs(active,recent,job_id,workspace,all_jobs)
    # Exact job lookup remains available even if older than recent limit.
    if job_id and not matched:
        with sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True,timeout=3) as d:
            d.row_factory=sqlite3.Row;d.execute("PRAGMA query_only=ON")
            row=d.execute("SELECT id,workspace,adapter,status,created,finished,code,session FROM jobs WHERE id=?",(job_id,)).fetchone()
            if row:matched=[dict(row)]
    mrun=sum(j["status"]=="RUNNING" for j in matched);mq=sum(j["status"]=="QUEUED" for j in matched)
    name=job_id or workspace or ("Todos" if all_jobs else "Adaptive Scheduler V3")
    print(f"\nPROCESO SELECCIONADO: {name} | Workers activos: {mrun} | En cola: {mq}")
    if not matched:print("  Sin trabajos asociados.")
    life={}
    with closing(sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True,timeout=3)) as conn:
        conn.row_factory=sqlite3.Row;conn.execute("PRAGMA query_only=ON")
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='acp_job_lifecycle'").fetchone():
            for j in matched[:(100 if details else max(8,mrun+mq))]:
                row=conn.execute("SELECT l.*, (SELECT count(*) FROM acp_job_checkpoints c WHERE c.job_id=l.job_id) AS checkpoints FROM acp_job_lifecycle l WHERE job_id=?",(j["id"],)).fetchone()
                if row:life[j["id"]]=dict(row)
    for j in matched[:(100 if details else max(8,mrun+mq))]:
        k=j["id"];w=wd.get(k);s=samples.get(k);old=previous.get(k);old_process=previous.get("proc:"+k)
        print(f"\n{j['status']:<12} {j['workspace']}/{j['adapter']} | {k}")
        age=(j["finished"] or now)-j["created"]
        started=w.get("started") if w else None
        runtime=(j["finished"] or now)-started if started else None
        print(f"  Desde envio: {elapsed(age)} | Ejecucion real: {elapsed(runtime)} | Workers asignados: {int(j['status']=='RUNNING')}")
        if k in life:
            l=life[k];print(f"  Ciclo durable: {l['phase']} | Reintentos pre-lanzamiento: {l['attempts']}/3 | Evidencias persistidas: {l['checkpoints']}")
            if j["status"]=="QUEUED" and l["not_before"]>now:print(f"  Espera de recuperacion segura: {elapsed(l['not_before']-now)}")
        if w:
            observed=w["observed"];fresh=j["status"]=="RUNNING" and 0<=now-observed<=45
            delta=rate=None
            if old and observed>old["observed"] and w["steps"]>=old["steps"]:
                delta=w["steps"]-old["steps"];rate=60*delta/(observed-old["observed"])
            if not old or observed>old["observed"]:previous[k]={"observed":observed,"steps":w["steps"],"delta":delta,"rate":rate,"sample":s,"sample_time":now}
            else:delta=old.get("delta");rate=old.get("rate")
            progress_age=now-w["last_progress"] if w.get("last_progress") and j["status"]=="RUNNING" else None
            idle=w["idle_seconds"]
            print(f"  Pasos observados: {w['steps']:>5} | Delta: {'N/D' if delta is None else '+'+str(delta)} | Ritmo: {'N/D' if rate is None else f'{rate:.1f}/min'} | Muestra: {elapsed(now-observed)} atras")
            print(f"  Ultimo paso: {stamp(w.get('last_progress'))} | Hace: {elapsed(progress_age)} | Telemetria: {'HISTORICA' if j['status']!='RUNNING' else 'VIGENTE' if fresh else 'DESACTUALIZADA'}")
            print(f"  Watchdog: {w['state']} | Inactividad medida: {elapsed(idle)} / {elapsed(timeout)} {bar(idle,timeout)}")
            if runtime and runtime>0:print(f"  Ritmo medio observado desde inicio: {60*w['steps']/runtime:.1f} pasos/min (sin total funcional conocido)")
            if not fresh and j["status"]=="RUNNING":print("  Aviso: no se infiere avance entre muestras del watchdog.")
        else:print("  Pasos / watchdog: N/D (sin instrumentacion en este trabajo)")
        if s:
            print(f"  PID CLI: {s['pid']} | Procesos SO: {s['processes']} (hijos: {s['children']}) | RSS agregado: {s['ram']/1024**2:.1f} MiB | CPU acumulada: {s['cpu_seconds']:.1f}s")
            if s["read"] is not None:print(f"  IO acumulado del arbol actual: lectura {s['read']/1024**2:.1f} MiB | escritura {s['written']/1024**2:.1f} MiB")
            if old_process and old_process["sample"]["pid"]==s["pid"] and old_process["sample"]["processes"]==s["processes"]:
                last=old_process["sample"];dt_sec=now-old_process["time"]
                if dt_sec>0 and s["cpu_seconds"]>=last["cpu_seconds"]:
                    cpu=100*(s["cpu_seconds"]-last["cpu_seconds"])/dt_sec
                    print(f"  Actividad CPU entre lecturas: {cpu:.1f}% de un nucleo (aprox.; no demuestra progreso)")
            previous["proc:"+k]={"sample":s,"time":now}
        elif j["status"]=="RUNNING":print("  PID CLI / recursos: N/D (identidad no verificada)")
        est=eta_estimate(j,w,history,now)
        if est and j["status"]=="RUNNING":
            mid,lo,hi,basis,n=est
            print(f"  ETA historico orientativo: {elapsed(mid)} | rango empirico {elapsed(lo)} - {elapsed(hi)} | llegada ~ {stamp(now+mid)}")
            print(f"  Confianza BAJA | n={n} casos historicos supervivientes | {basis}; misma CLI/workspace, tarea no necesariamente equivalente")
        elif j["status"]=="SUCCEEDED":print("  ETA: completado")
        elif j["status"]=="RUNNING":print("  ETA: N/D (muestra historica insuficiente o duracion fuera de historial)")
        elif j["status"]=="QUEUED":
            reasons=[]
            if type(cap) is int and len(running)>=cap:reasons.append("slots ocupados")
            if any(r["workspace"]==j["workspace"] for r in running):reasons.append("workspace ocupado")
            if j["workspace"] in blocked:reasons.append("recuperacion requerida")
            print("  Cola: "+(", ".join(reasons) or "orden de admision")+" | ETA inicio: N/D")
        else:print("  ETA: no aplicable (estado final sin exito)")
    items,changed=backlog()
    if items and not no_plan and (not workspace or workspace=="ai_control_plane") and not job_id:
        done=sum(s.upper().startswith("DONE") for _,_,s in items);partial=sum(s.upper().startswith("PARTIAL") for _,_,s in items)
        print("\nPLAN ADAPTIVE SCHEDULER | DOCUMENTO DE BACKLOG (NO ES UN PROCESO ACTIVO)")
        print(f"  {bar(done,len(items),30)} {100*done/len(items):.1f}% | DONE {done}/{len(items)} | PARTIAL {partial} | actualizado {stamp(changed)}")
        print("  ETA global: N/D (sin duraciones comparables por paquete ni ruta critica persistida)")
        print("  "+" | ".join(f"{i}:{'OK' if s.upper().startswith('DONE') else 'PAR' if s.upper().startswith('PARTIAL') else 'PEND'}" for i,_,s in items))
        if details:
            for i,n,s in items:print(f"  {i} [{s}] {n}")
        for f in ("HANDOFF.md","stage1-evidence.json"):
            p=ROOT/f;print(f"  {f}: {stamp(p.stat().st_mtime) if p.is_file() else 'no generado'}")
    print("\nWorkers = jobs RUNNING (slots del MCP). CLI vivos = PID verificado. Hijos SO no equivalen a subagentes.")
    print("Pasos = eventos observados, no porcentaje funcional. ETA orientativo, no garantia; no estimamos con datos inexistentes.")

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--once",action="store_true");a.add_argument("--interval",type=float,default=2)
    group=a.add_mutually_exclusive_group();group.add_argument("--job-id");group.add_argument("--workspace");group.add_argument("--all",action="store_true")
    a.add_argument("--details",action="store_true")
    a.add_argument("--no-plan",action="store_true",help="Hide documentary development backlog")
    a.add_argument("--config",help="Native local worker config.json")
    a.add_argument("--project-root",help="Optional backlog/HANDOFF directory")
    args=a.parse_args()
    global ROOT
    if args.project_root:ROOT=Path(args.project_root)
    if not math.isfinite(args.interval) or args.interval<1:a.error("--interval debe ser >= 1")
    previous={}
    while True:
        if not args.once and sys.stdout.isatty():print("\033[2J\033[H",end="")
        try:
            db,c=database(args.config);render(db,c,previous,args.job_id,args.workspace,args.all,args.details,args.no_plan)
        except (sqlite3.Error,OSError,ValueError,KeyError) as ex:
            print("Lectura temporalmente no disponible:",type(ex).__name__,str(ex))
            if args.once:return 1
        if args.once:return 0
        time.sleep(args.interval)

if __name__=="__main__":
    try:raise SystemExit(main())
    except KeyboardInterrupt:print("\nMonitor cerrado. Los trabajos siguen en MCP.")
