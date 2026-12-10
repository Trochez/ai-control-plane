"""Local, non-elevated pending-batch inbox. No browser automation.

Show completed, unacknowledged batches after the grace period, including
uncertain previous send attempts. Only explicit human clicks open a chat or
copy its reminder. Never acknowledge a result, replay a job, or solve a
verification challenge. No browser profile access or automatic navigation.
"""
import argparse,json,os,time,webbrowser
from pathlib import Path
from batch_events import transaction
from normal_batches import Normal,OWNER,chat_url

def pending(n,now=None):
    now=time.time() if now is None else now
    with transaction(n.l.path) as d:
        rows=[dict(r) for r in d.execute("""SELECT b.id,b.completed,o.url,o.ready_at,o.browser_state,c.event_id
          FROM batches b JOIN normal_origin o ON o.batch=b.id JOIN completion c ON c.batch=b.id
          WHERE b.owner=? AND b.state='COMPLETE' AND o.ack IS NULL AND o.ready_at<=?
          ORDER BY o.ready_at,b.id""",(OWNER,now-n.delay))]
        out=[]
        for r in rows:
            if r["url"] not in n.urls:continue
            spaces={x[0] for x in d.execute("SELECT DISTINCT workspace FROM members WHERE batch=?",(r["id"],))}
            if not spaces<=n.spaces:continue
            r["message"]="ACP: terminó el lote "+r["id"]+". Consulta batch_status y todas las páginas batch_results; valida los resultados y continúa solo si corresponde. No dupliques trabajos. Evento "+r["event_id"]+"."
            out.append(r)
        return out

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--config",required=True);p.add_argument("--once",action="store_true");a=p.parse_args()
    if not os.isatty(0):raise SystemExit("Local interactive terminal required")
    if os.name=="nt":
        import ctypes
        if ctypes.windll.shell32.IsUserAnAdmin():raise SystemExit("Run in normal user terminal, not elevated")
    elif os.geteuid()==0:raise SystemExit("Do not run as root")
    import bridge
    cfg=Path(a.config).resolve(strict=True)
    q=bridge.Queue(bridge.load(cfg));n=Normal(q)
    def poll():
        if bridge.immutable_config(bridge.load(cfg))!=bridge.immutable_config(q.c):raise ValueError("Policy changed; restart locally")
        n.tick()
        return pending(n)
    if a.once:
        rows=poll()
        print(json.dumps({"pending":[{"batch_id":r["id"],"browser_state":r["browser_state"],"event_id":r["event_id"]} for r in rows]},ensure_ascii=True));return
    import tkinter as tk
    root=tk.Tk();root.title("ACP — bandeja local de lotes");root.geometry("770x430")
    tk.Label(root,text="Avisos pendientes — envío manual, sin automatización de navegador",wraplength=740).pack(pady=10)
    status=tk.StringVar(value="Consultando...")
    tk.Label(root,textvariable=status,wraplength=740).pack(pady=4)
    listing=tk.Listbox(root,width=100,height=8,exportselection=False);listing.pack(fill="both",expand=True,padx=12)
    selected={}
    def current():
        ix=listing.curselection()
        if not ix:return None
        r=selected.get(ix[0])
        if not r:return None
        # Recheck the exact current allowlist and ACK before user action.
        try:return next((v for v in poll() if v["id"]==r["id"]),None)
        except Exception:return None
    def open_chat():
        r=current()
        if r:webbrowser.open(chat_url(r["url"]),new=2)
    def copy():
        r=current()
        if r:root.clipboard_clear();root.clipboard_append(r["message"]);root.update()
    tk.Button(root,text="Abrir chat seleccionado (manual)",command=open_chat).pack(pady=4)
    tk.Button(root,text="Copiar aviso seleccionado",command=copy).pack(pady=4)
    tk.Button(root,text="Cerrar bandeja",command=root.destroy).pack(pady=4)
    def refresh():
        try:
            rows=poll()
            prev=listing.curselection();old=selected.get(prev[0],{}).get("id") if prev else None
            if list(selected.values())!=rows:
                listing.delete(0,"end");selected.clear()
                for i,r in enumerate(rows):
                    selected[i]=r;listing.insert("end",r["id"]+" | "+r["browser_state"])
                    if r["id"]==old:listing.selection_set(i)
            status.set(str(len(rows))+" lotes completos sin confirmación. Nunca se envía ni se repite un mensaje automáticamente.")
        except Exception as e:status.set("Lectura no disponible: "+type(e).__name__)
        root.after(3000,refresh)
    refresh();root.mainloop()
if __name__=="__main__":main()
