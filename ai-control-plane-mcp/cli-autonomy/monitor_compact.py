"""Compact all-project monitor inspired by Plan03 V4; read-only ACP V7 data source."""
from __future__ import annotations
import argparse,datetime as dt,json,math,os,re,shutil,sqlite3,stat,time
from pathlib import Path
import monitor_adaptive as m

def safe_file(p,root):
    try:
        p=p.absolute();root=root.resolve(strict=True)
        if not p.is_relative_to(root):return False
        for x in (p,*p.parents):
            if not x.is_relative_to(root):break
            s=x.lstat()
            if stat.S_ISLNK(s.st_mode) or getattr(s,"st_file_attributes",0)&0x400:return False
        s=p.stat()
        return stat.S_ISREG(s.st_mode) and s.st_nlink==1 and p.resolve().is_relative_to(root)
    except (OSError,ValueError):return False
def evidence(c,j):
    """Optional operator-maintained exact-job mappings; never scan arbitrary folders."""
    mapping=c.get("monitor_job_views",{})
    meta=mapping.get(j["id"],{}) if isinstance(mapping,dict) else {}
    if not isinstance(meta,dict):return {},[]
    root=c.get("workspaces",{}).get(j["workspace"])
    folder=meta.get("folder")
    if not isinstance(root,str) or not isinstance(folder,str):return {},[]
    rel=Path(folder)
    if rel.is_absolute() or not rel.parts or any(x in (".","..") or ":" in x for x in rel.parts):return {},[]
    try:
        base=Path(root).resolve(strict=True);p=base/rel
        if not p.is_dir() or not p.resolve().is_relative_to(base):return {},[]
        # Refuse links/reparse points at each component below the registered root.
        for x in (p,*p.parents):
            if not x.is_relative_to(base):break
            st=x.lstat()
            if stat.S_ISLNK(st.st_mode) or getattr(st,"st_file_attributes",0)&0x400:return {},[]
        files=[]
        for i,f in enumerate(p.iterdir()):
            if i>=512:break
            if f.suffix.lower() not in (".py",".md",".json",".log",".txt") or re.search("secret|credential|token|password|private|\\.env",f.name,re.I):continue
            if not safe_file(f,base):continue
            st=f.stat()
            if st.st_size:files.append((m.safe(f.name,100),st.st_mtime,st.st_size))
        x={};f=p/"progress.json"
        if safe_file(f,base) and f.stat().st_size<=16384:
            try:
                with f.open("rb") as h:raw=h.read(16385)
                x=json.loads(raw.decode("utf-8-sig")) if len(raw)<=16384 else {}
            except (OSError,ValueError):pass
        return x if isinstance(x,dict) else {},sorted(files,key=lambda f:f[1],reverse=True)[:5]
    except (OSError,ValueError):return {},[]
def units(n,t):
    return type(n) is int and type(t) is int and 0<=n<=t and t>0
def progress_bar(n,t):
    if not units(n,t):return "[------------------------------] N/D"
    return "["+"#"*int(30*n/t)+"-"*(30-int(30*n/t))+f"] {100*n/t:6.2f}% ({n}/{t})"
def render(s,c,now):
    alive,hb,ident=m.worker_health(s["meta"],now)
    active=s["active"]
    head=["="*80,"ACP | MONITOR LIVE COMPACT | "+dt.datetime.fromtimestamp(now).strftime("%Y-%m-%d %H:%M:%S"),"="*80,
          f"RUNNING: {sum(j['status']=='RUNNING' for j in active)} | QUEUED: {sum(j['status']=='QUEUED' for j in active)} | Worker: {'ACTIVO' if alive else 'NO VERIFICADO'} | Heartbeat: {m.elapsed(now-hb if hb else None)}",
          f"Proyectos activos: {len({j['workspace'] for j in active})} | Bloqueos: {len(s['blocked'])}"]
    cards=[]
    for j in s["selected"]:
        x,files=evidence(c,j)
        u=j.get("units") or {};n,t=u.get("completed"),u.get("total")
        stage=u.get("phase") or j.get("phase") or "N/D"
        basis="declarado por carga"
        if not units(n,t):
            n,t=x.get("completed"),x.get("total")
            stage=x.get("stage",stage) if units(n,t) else stage
            basis="reporte de archivo, no verificado" if units(n,t) else "sin denominador medible"
        g=s["graphs"].get(j.get("graph_id")) if j.get("graph_id") else None
        if not units(n,t) and g:
            n,t=g["counts"]["SUCCEEDED"],g["total"];basis="tareas OK del grafo (no avance interno del nodo)"
        td,tt=x.get("tests_done"),x.get("tests_total")
        last=max([v[1] for v in files]+[z for z in (j.get("last_progress"),u.get("advanced")) if type(z) in (int,float) and math.isfinite(z)],default=None)
        quiet=now-last if last is not None else None
        stalled=j["status"]=="RUNNING" and quiet is not None and quiet>=1200
        est=m.unit_eta(u,now) if u else None
        est=est or j.get("eta")
        eta="N/D (en cola)" if j["status"]=="QUEUED" else "N/D (sin cambio reciente)" if stalled else m.fmt_eta(est,now)+" | no calibrado" if est else "N/D (sin evidencia comparable)"
        title=f"Proyecto: {m.safe(j['workspace'])} | {j['status']} | {m.safe(j['adapter'])}"
        if j.get("node_name"):title+=" | "+m.safe(j["node_name"],50)
        a=["-"*80,title,f"Job: {j['id']} | Desde despacho (incluye cola): {m.elapsed(now-j['created'])}",
           "Hitos: "+progress_bar(n,t)+" | "+basis,
           "Fase: "+m.safe(str(stage),100),
           "Pruebas reportadas: "+progress_bar(td,tt)+(" | no equivale a gate aprobado" if units(td,tt) else ""),
           "Ultimo cambio visible: "+(m.elapsed(quiet)+" atras" if quiet is not None else "N/D")+(" | ALERTA: posible espera >=20 min" if stalled else ""),
           "ETA restante: "+eta]
        for name,ts,size in files:a.append(f"  {m.stamp(ts)} {size:>9,} B  {name}")
        cards.append(a)
    if not cards:cards=[["Sin trabajos activos. La ausencia de jobs no certifica apagado seguro."]]
    recent=s.get("recent",[])
    if recent:
        cards.append(["ULTIMOS RESULTADOS (estado CLI, no del gate)"]+[f"  {m.safe(j['workspace'])} | {j['status']} | {m.safe(j['adapter'])} | {m.elapsed(j['finished']-j['created'])} | {j['id']} | exit={j['code']}" for j in recent])
    return head,cards,["Ctrl+C solo cierra el monitor | Solo lectura"]
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--config");p.add_argument("--once",action="store_true");p.add_argument("--interval",type=float,default=3)
    p.add_argument("--workspace");p.add_argument("--views",type=Path,help="Optional separate local exact-job evidence mappings.");a=p.parse_args(argv)
    if not math.isfinite(a.interval) or a.interval<1:p.error("interval >= 1")
    previous=set()
    def frame():
        now=time.time();db,c=m.dbpath(a.config);s=m.snapshot(db,now,previous,workspace=a.workspace)
        if a.views:
            with a.views.open("rb") as h:raw=h.read(262145)
            if len(raw)>262144:raise ValueError("Views file exceeds bound")
            v=json.loads(raw.decode("utf-8-sig"))
            if not isinstance(v,dict):raise ValueError("Views must be an object")
            c=dict(c,monitor_job_views=v)
        with m.readonly(db) as d:
            where=" AND workspace=?" if a.workspace else ""
            s["recent"]=[dict(r) for r in d.execute("SELECT id,workspace,adapter,status,created,finished,code FROM jobs WHERE status NOT IN ('RUNNING','QUEUED') AND finished IS NOT NULL"+where+" ORDER BY finished DESC,id LIMIT 4",(a.workspace,) if a.workspace else ())]
        previous.clear();previous.update(j["id"] for j in s["active"])
        return now,*render(s,c,now)
    if a.once:
        _,h,c,f=frame();print("\n".join(h+[line for card in c for line in [""]+card]+f));return 0
    try:
        with m.StableScreen() as screen:
            while True:
                try:
                    now,h,c,f=frame();w,z=shutil.get_terminal_size((120,32))
                    lines=m.viewport(h,c,f,z,None,now,6,w) if screen.enabled else h+[line for card in c for line in [""]+card]+f
                except (OSError,sqlite3.Error,ValueError,KeyError,TypeError) as e:
                    w,z=shutil.get_terminal_size((120,32));lines=["Monitor temporalmente no disponible: "+type(e).__name__]
                screen.draw(lines,w,z);time.sleep(a.interval)
    except KeyboardInterrupt:return 0
if __name__=="__main__":raise SystemExit(main())
