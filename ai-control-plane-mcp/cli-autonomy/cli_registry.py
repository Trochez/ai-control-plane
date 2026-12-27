"""Operator-local native CLI discovery. Register only while bridge is stopped."""
import acp_background
import argparse, json, os, shutil, subprocess, tempfile
from pathlib import Path
import bridge

def executable(name, explicit=None):
    p=explicit or shutil.which(name+".exe" if os.name=="nt" else name)
    if not p: return None
    p=Path(p).resolve(strict=True)
    if not p.is_file(): raise ValueError("Not an executable: "+name)
    return str(p)

def help_text(path,*args):
    p=subprocess.run([path,*args,"--help"],capture_output=True,encoding="utf-8",errors="replace",timeout=20,stdin=subprocess.DEVNULL,shell=False,creationflags=acp_background.console_flags())
    if p.returncode: raise ValueError("CLI help failed")
    return p.stdout

def discover(c,forge_path=None,forge_only=False):
    adapters=c["adapters"]
    for name in (("forge",) if forge_only else ("forge","pax","codex")):
        try:
            old=adapters.get(name)
            explicit=forge_path if name=="forge" and forge_path else None
            # Keep the configured Forge executable unless the operator explicitly changes it.
            path=old["start"][0] if name=="forge" and old and not explicit and Path(old["start"][0]).is_file() else executable(name,explicit)
            if not path and old and Path(old["start"][0]).is_file(): path=old["start"][0]
            if not path: continue
            if name=="forge":
                h=help_text(path,"run")
                if not all(x in h for x in ("--session-id","--resume","--output-format","--no-publish-to-fleet","--mode","bypass")): raise ValueError("Incompatible Forge help")
                common=[path,"run","--mode","bypass","--no-publish-to-fleet","--output-format","json"]
                adapters[name]={"session_mode":"assigned","result_format":"forge-json","start":common+["--session-id","{session}","{prompt}"],"resume":common+["--resume","{session}","{prompt}"]}
            elif not old and name=="pax":
                h=help_text(path)
                if not all(x in h for x in ("--session-id","--resume")): raise ValueError("Incompatible Pax help")
                adapters[name]={"session_mode":"assigned","start":[path,"--session-id","{session}","-p","{prompt}"],"resume":[path,"--resume","{session}","-p","{prompt}"]}
            elif not old and name=="codex":
                h=help_text(path,"exec")
                if "--json" not in h or "resume" not in h: raise ValueError("Incompatible Codex help")
                adapters[name]={"session_mode":"jsonl","start":[path,"exec","--json","--sandbox","workspace-write","{prompt}"],"resume":[path,"exec","resume","--json","{session}","{prompt}"]}
        except (OSError,ValueError,subprocess.TimeoutExpired) as e:
            if name=="forge" and (forge_path or old or forge_only): raise
            print("DISCOVERY_SKIP",name,type(e).__name__)
    return c

def register(path,forge_path=None,forge_only=False):
    path=Path(path).resolve(strict=True)
    c=json.loads(path.read_text(encoding="utf-8-sig"))
    q=bridge.Queue(bridge.load(path))
    # Local caller must also verify that worker and stdio gateway are stopped.
    with q.db(True) as db:
        if db.execute("SELECT count(*) FROM jobs WHERE status IN ('QUEUED','RUNNING')").fetchone()[0]:
            if forge_path or forge_only or not q.available(q.active(db)):
                raise ValueError("Queue not drained; explicit registration or unavailable active executable")
            print("CLI_REGISTRY_REUSED: pending jobs; no registry mutation")
            return
        discover(c,forge_path,forge_only)
        if forge_only and "forge" not in c["adapters"]: raise ValueError("Forge unavailable")
        fd,tmp=tempfile.mkstemp(prefix="config.",suffix=".json",dir=path.parent)
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as f:
                json.dump(c,f,ensure_ascii=False,indent=2); f.flush(); os.fsync(f.fileno())
            bridge.load(tmp)
            os.replace(tmp,path)
        finally:
            if os.path.exists(tmp): os.unlink(tmp)
    print("CLI_REGISTRY_READY",",".join(c["adapters"]))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--config",required=True);p.add_argument("--forge-path");p.add_argument("--forge-only",action="store_true")
    a=p.parse_args();register(a.config,a.forge_path,a.forge_only)
