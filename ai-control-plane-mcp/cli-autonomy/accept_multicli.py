"""Opt-in native Forge acceptance in a disposable workspace; never touches the active queue."""
import argparse,json,tempfile,sys,uuid
from pathlib import Path
import bridge
from cli_registry import discover

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--forge-path",required=True);ap.add_argument("--live",action="store_true");a=ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="acp-forge-acceptance-") as temp:
        p=Path(temp); w=p/"workspace";w.mkdir();(p/"state").mkdir()
        (w/"README.md").write_text("Disposable read-only test fixture.\n",encoding="utf-8")
        c={"enabled":True,"workers":1,"timeout_seconds":25,"state_dir":str(p/"state"),"workspaces":{"test":str(w)},"default_adapter":"forge","adapters":{},"legacy_argv":[sys.executable]}
        discover(c,a.forge_path); c["adapters"]={"forge":c["adapters"]["forge"]}
        for field in ("start","resume"):
            arr=c["adapters"]["forge"][field]
            arr[2:2]=["--mode","plan"]+([] if a.live else ["--mock"])
        q=bridge.Queue(c)
        nonce="ACP-FORGE-"+uuid.uuid4().hex[:10]
        one=q.submit("test","Read no files, use no tools. Reply exactly "+nonce,"accept-"+uuid.uuid4().hex)
        bridge.run_job(q,q.claim()); one=q.status(one["id"],True)
        print(json.dumps({"test":"native_live" if a.live else "native_mock","status":one["status"],"adapter":one["adapter"],"session":one["session"],"code":one["code"],"nonce_matched":nonce in (one["answer"] or ""),"error":one["error"] if one["status"]!="SUCCEEDED" else ""}),flush=True)
        assert one["status"]=="SUCCEEDED"
        if a.live:
            assert nonce in one["answer"]
            return
        two=q.submit("test","Continue the previous session. No file modifications.","accept-"+uuid.uuid4().hex,session_id=one["session"])
        j=q.claim();assert j["native_id"]==one["session"]
        bridge.run_job(q,j);two=q.status(two["id"],True)
        print(json.dumps({"test":"native_mock_resume","status":two["status"],"adapter":two["adapter"],"session":two["session"],"code":two["code"],"error":two["error"] if two["status"]!="SUCCEEDED" else ""}),flush=True)
        assert two["status"]=="SUCCEEDED" and two["session"]==one["session"]
if __name__=="__main__":main()
