"""ACP V8 bilingual compact overview candidate. Read-only. No worker changes.
Requires the exact locally verified V8 monitor reader; not a replacement for its detailed view.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import textwrap
import time

BASE_SHA256 = "7f2937b92f06c01eac91ed6e69be5e3e469b40ac1197c819c3bc3b8fe8d8d563"
def load_base():
    base = Path(os.environ["LOCALAPPDATA"]) / "ACP-CLI-Autonomy-v2" / "monitor_adaptive.py"
    if hashlib.sha256(base.read_bytes()).hexdigest() != BASE_SHA256:
        raise ValueError("Installed V8 differs from verified baseline; review compatibility.")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(base.parent))
    spec = importlib.util.spec_from_file_location("acp_v8_reader", base)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def t(lang, en, es):
    return en if lang == "en" else es

def safe(v, limit=100):
    return "".join(ch if ch.isprintable() else " " for ch in str(v))[:limit]

def duration(v, lang):
    if v is None or not math.isfinite(v):
        return t(lang, "N/A", "N/D")
    h, r = divmod(max(0, int(v)), 3600)
    m, s = divmod(r, 60)
    return f"{h:02}:{m:02}:{s:02}"

def remaining(est, lang):
    if not est:
        return t(lang, "N/A", "N/D")
    return (duration(est[0], lang) + " [" + duration(est[1], lang) + "-" +
            duration(est[2], lang) + "] " + t(lang, "low confidence", "baja confianza"))

def reasons(j, s, now, alive, rt, lang):
    r = []
    if not alive:
        r.append(t(lang, "worker unverified", "worker no verificado"))
    if j["workspace"] in s["blocked"]:
        r.append(t(lang, "recovery required", "recuperacion requerida"))
    if j.get("deps"):
        r.append(t(lang, "dependencies", "dependencias") + ": " +
                 ", ".join(safe(d.get("name") or d["prerequisite"][:8], 30) + ":" +
                           safe(d.get("status"), 30) for d in j["deps"]))
    import worktree_monitor
    wt=worktree_monitor.reason(s.get("worktree_custody",{"workspaces":{},"graphs":[]}),j)
    labels={"worktree_integration_locked":("integration fence held","bloqueo de integracion activo"),"worktree_custody_uncertain":("custody uncertain","custodia incierta"),"worktree_profile_disabled_custody_retained":("profile disabled; custody retained","perfil desactivado; custodia retenida"),"worktree_admission_not_verified":("worktree admission pending; not verified","admision worktree pendiente; no verificada"),"worktree_exact_graph_required":("exact worktree graph required","grafo worktree exacto requerido")}
    if wt:r.append(t(lang,*labels[wt]))
    elif any(x["status"] == "RUNNING" and x["workspace"] == j["workspace"] for x in s["active"]):
        r.append(t(lang, "workspace busy", "workspace ocupado"))
    if (j.get("not_before") or 0) > now:
        r.append(t(lang, "retry in ", "reintento en ") + duration(j["not_before"]-now, lang))
    if j.get("backoff", {}).get("until_ts", 0) > now:
        r.append(t(lang, "provider cooldown", "proveedor en cooldown"))
    elif j.get("backoff", {}).get("probe_job"):
        r.append(t(lang, "provider recovery probe", "prueba recuperacion proveedor"))
    if not r and rt.get("reason") not in (None, "idle_no_demand", "draining"):
        r.append("scheduler: " + safe(rt["reason"]))
    return "; ".join(r) or t(lang, "admission pending; cause unavailable", "admision pendiente; causa no disponible")

def render(base, s, c, now, lang="es", details=False):
    alive, hb, ident = base.worker_health(s["meta"], now)
    running = sum(j["status"] == "RUNNING" for j in s["active"])
    queued = len(s["active"])-running
    policy = c.get("adaptive_scheduler", c.get("workers"))
    maximum = policy.get("maximum") if isinstance(policy, dict) else policy
    rt = json.loads(s["meta"].get("adaptive_runtime", "{}"))
    header = [
        "ACP V9 OVERVIEW | " + t(lang, "READ ONLY | NO ROTATION", "SOLO LECTURA | SIN ROTACION"),
        t(lang, "Worker", "Worker") + ": " + t(lang, "ACTIVE", "ACTIVO") if alive else
            "Worker: " + t(lang, "UNVERIFIED", "NO VERIFICADO"),
        t(lang, "Running", "Activos") + f" {running} | " + t(lang, "Queued", "En cola") +
        f" {queued} | " + t(lang, "Fixed maximum", "Maximo fijo") + ": " +
        (str(maximum) if maximum is not None else t(lang, "NONE", "NINGUNO")) +
        " | " + t(lang, "Selected jobs", "Trabajos seleccionados") + f": {len(s['selected'])}"
    ]
    header[1] += f" | v{safe(ident.get('version','?'))} | PID {safe(ident.get('pid','?'))} | " + t(lang, "heartbeat ", "heartbeat ") + duration(now-hb if hb else None, lang)
    try:
        import psutil
        mem = psutil.virtual_memory()
        header.append(f"CPU {psutil.cpu_percent():.1f}% | RAM {mem.percent:.1f}% | " + t(lang, "Free ", "Libre ") + f"{mem.available/2**30:.2f} GiB")
    except (ImportError, OSError):
        pass
    rows = []
    custody=s.get("worktree_custody",{"workspaces":{},"leases":[]})
    for w,x in custody["workspaces"].items():
        counts=", ".join(f"{k}:{v}" for k,v in sorted(x["lease_counts"].items())) or "-"
        rows.append(f"WT {safe(w)} | "+t(lang,"profile","perfil")+(": ON" if x["configured"] else ": OFF")+" | "+t(lang,"graphs","grafos")+f": {x['active_graphs']} | {counts} | "+t(lang,"archived","archivados")+f": {x['archived']} | "+t(lang,"fence","bloqueo")+(": ON" if x["integration_locked"] else ": OFF"))
    for gid, g in s["graphs"].items():
        k, n = g["counts"].get("SUCCEEDED",0), g["total"]
        eta = g.get("estimate") or g.get("rate")
        rows.append(t(lang, "GRAPH", "GRAFO") + f" {safe(gid)} | {k}/{n} " +
                    t(lang, "successful", "exitosas") + " | " +
                    t(lang, "unsuccessful", "no exitosas") + f" {g['bad']} | ETA: " +
                    (t(lang, "finished", "terminado") if not g["remaining"] else remaining(eta, lang)))
    for j in s["selected"]:
        state = j["status"]
        label = safe(j.get("node_name") or j["workspace"], 50)
        identity = f"{state} {label} | {safe(j['workspace'])}/{safe(j['adapter'])} | {safe(j['id'])}"
        age = duration(now - (j.get("started") or j["created"]), lang)
        if state == "QUEUED":
            rows.append(identity + " | " + age + " | " + reasons(j,s,now,alive,rt,lang))
        else:
            units = j.get("units") or {}
            pct, basis, raw, total = base.display_progress(j,now)
            progress = (f"{raw}/{total} " + t(lang,"declared","declaradas") if total else
                        f"{pct:.1f}% " + t(lang,"display estimate only","estimacion visual"))
            rows.append(identity + " | " + age + " | " + progress + " | ETA " + remaining(j.get("eta"),lang))
        lease=next((x for x in custody["leases"] if x["job"]==j["id"]),None)
        if lease:rows.append("  WT "+safe(lease["state"])+" | "+safe(lease["path"],220))
        if details:
            rows.append("  " + t(lang,"Phase","Fase") + ": " + safe(j.get("phase") or "-") +
                        " | " + t(lang,"Checkpoints","Evidencias") + f": {j.get('checkpoints',0)}" +
                        " | " + t(lang,"Verified steps","Pasos verificados") + ": " + safe(j.get("steps")) +
                        " | " + t(lang,"Inactivity","Inactividad") + ": " + duration(j.get("idle_seconds"),lang) +
                        " | watchdog: " + safe(j.get("watchdog") or "-"))
        if j.get("stop",{}).get("state") == "REQUESTED":
            rows.append("  " + t(lang,"STOP REQUESTED","CANCELACION SOLICITADA"))
        if j.get("diagnostic"):
            rows.append("  " + t(lang,"Unconfirmed alert","Alerta no concluyente") + ": " + safe(j["diagnostic"].get("kind")))
    if not rows:
        rows = [t(lang,"No active or queued jobs in selection.","Sin trabajos activos o en cola en la seleccion.")]
    return header, rows

def fixed_view(header, rows, width, height, page, lang):
    # No automatic rotation. Wrap every row, including job IDs, before paginating.
    width = max(1,width-1)
    height = max(1,height)
    def wrap(lines):
        return [part for line in lines for part in (textwrap.wrap(line,width=width,break_long_words=True,break_on_hyphens=False) or [""])]
    head, body = wrap(header), wrap(rows)
    if height == 1:
        return [t(lang,"Enlarge terminal or use --once","Amplia terminal o usa --once")[:width]]
    if len(head) >= height-1:
        body = head + body
        head = []
    available = max(1,height-len(head)-1)
    pages = max(1,math.ceil(len(body)/available))
    selected = min(max(1,page),pages)
    note = (t(lang,"Page","Pagina") + f" {selected}/{pages} | " +
            (t(lang,"all rows fit","todas las filas visibles") if pages == 1 else
             t(lang,"overflow: --page N or --once","desborde: --page N o --once")))
    # Preserve page indicator even in narrow terminals.
    if len(note) > width:
        note = f"{selected}/{pages} | " + t(lang,"--once","--once")
    return head+[note[:width]]+body[(selected-1)*available:selected*available]

def parser():
    a = argparse.ArgumentParser(description="Read-only ACP V9 compact overview / Vista compacta ACP V9")
    a.add_argument("--lang", choices=("es","en"),default="es",help="Display language / idioma")
    a.add_argument("--once",action="store_true",help="Print all rows once / imprimir todas las filas")
    a.add_argument("--interval",type=float,default=1,help="Refresh seconds, >= 1 / segundos >= 1")
    a.add_argument("--single-page","--no-rotate",action="store_true",help="Fixed compact view (default) / vista fija (predeterminada)")
    a.add_argument("--page",type=int,default=1,help="Fixed page if overflow, >= 1 / pagina fija si desborde")
    a.add_argument("--details",action="store_true",help="Additional checkpoint and watchdog row / fila adicional")
    a.add_argument("--config",help="Reviewed local config path / ruta config local revisada")
    g=a.add_mutually_exclusive_group()
    g.add_argument("--all",action="store_true")
    g.add_argument("--job-id")
    g.add_argument("--workspace")
    g.add_argument("--graph-id")
    return a

def main(argv=None):
    a=parser()
    x=a.parse_args(argv)
    if not math.isfinite(x.interval) or x.interval<1:
        a.error("--interval >= 1")
    if x.page<1:
        a.error("--page >= 1")
    try:
        base=load_base()
    except (OSError,ValueError,ImportError) as ex:
        print(t(x.lang,"Baseline unavailable","Baseline no disponible")+": "+safe(ex),file=sys.stderr)
        return 2
    def frame():
        db,c=base.dbpath(x.config)
        now=time.time()
        s=base.snapshot(db,now,(),x.job_id,x.workspace,x.graph_id)
        import worktree_monitor
        with base.readonly(db) as d:s["worktree_custody"]=worktree_monitor.read(d,c)
        return render(base,s,c,now,x.lang,x.details)
    def error(ex):
        return [t(x.lang,"Read temporarily unavailable","Lectura temporalmente no disponible")+": "+type(ex).__name__], []
    if x.once:
        try:
            h,r=frame()
        except (sqlite3.Error,OSError,ValueError,KeyError,TypeError) as ex:
            print(error(ex)[0][0]); return 1
        print("\n".join(h+r)); return 0
    with base.StableScreen() as screen:
        while True:
            start=time.monotonic()
            try:
                h,r=frame()
            except (sqlite3.Error,OSError,ValueError,KeyError,TypeError) as ex:
                h,r=error(ex)
            w,hgt=shutil.get_terminal_size((120,32))
            lines=fixed_view(h,r,w,hgt,x.page,x.lang) if screen.enabled else h+r
            screen.draw(lines,w,hgt)
            time.sleep(max(.05,x.interval-(time.monotonic()-start)))
if __name__=="__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(0)
