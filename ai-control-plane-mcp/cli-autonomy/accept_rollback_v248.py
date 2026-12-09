"""ROL-01: isolated v247 -> v248 -> v247 compatibility, no live state access."""
import argparse,json,sqlite3,subprocess,sys,tempfile
from pathlib import Path
from contextlib import closing

def run(source,cfg,code):
    p=subprocess.run([sys.executable,"-B","-c","import sys;sys.path.insert(0,sys.argv[1]);import bridge;q=bridge.Queue(bridge.load(sys.argv[2]));"+code,str(source),str(cfg)],cwd=source,capture_output=True,text=True,encoding="utf-8",check=True,timeout=30)
    return json.loads(p.stdout)
def integrity(db,expected):
    with closing(sqlite3.connect(db)) as d:
        assert d.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        assert int(d.execute("SELECT value FROM adaptive_meta WHERE key='schema_version'").fetchone()[0])==expected
        return d.execute("SELECT id,workspace,adapter,native_id FROM sessions ORDER BY id").fetchall()
def main(old,new):
    with tempfile.TemporaryDirectory(prefix="acp-v248-rollback-") as t:
        root=Path(t).resolve()
        for n in ("state","a","b"):(root/n).mkdir()
        cfg=root/"config.json";db=root/"state"/"jobs-v2.sqlite3";backup=root/"before.sqlite3"
        c={"enabled":True,"workers":2,"timeout_seconds":20,"state_dir":str(root/"state"),
           "workspaces":{"a":str(root/"a"),"b":str(root/"b")},"default_adapter":"fixture",
           "adapters":{"fixture":{"session_mode":"none","start":[sys.executable,"-c","print('FIXTURE_OK')","{prompt}"]}},
           "legacy_argv":[sys.executable]}
        cfg.write_text(json.dumps(c),encoding="utf-8")
        before=run(old,cfg,"assert bridge.VERSION=='2.4.7-rc1';a=q.submit('a','fixture','rollback-248-0001');b=q.submit('b','fixture','rollback-248-0002');bridge.run_job(q,q.claim(durable=True));print(bridge.js(q.list()))")
        assert {r["status"] for r in before}=={"QUEUED","SUCCEEDED"}
        original_sessions=integrity(db,7)
        with closing(sqlite3.connect(db)) as src,closing(sqlite3.connect(backup)) as dst:src.backup(dst)
        after=run(new,cfg,"assert bridge.VERSION=='2.4.8-rc1';q.heartbeat();p=q.submit('a','fixture','rollback-248-plan',progress_plan_enabled=True);bridge.worker(q.c,once=True);print(bridge.js(q.list()))")
        assert {r["id"] for r in before}<{r["id"] for r in after} and len(after)==3
        assert all(r["status"]=="SUCCEEDED" for r in after)
        all_sessions=integrity(db,8)
        assert set(original_sessions)<set(all_sessions)
        rollback=run(old,cfg,"assert bridge.VERSION=='2.4.7-rc1';print(bridge.js(q.list()))")
        assert rollback==after and integrity(db,8)==all_sessions
        with closing(sqlite3.connect(db)) as d:
            assert d.execute("SELECT count(*) FROM acp_progress_plan").fetchone()[0]==1
            assert d.execute("SELECT count(*) FROM jobs WHERE status IN ('QUEUED','RUNNING')").fetchone()[0]==0
        assert integrity(backup,7)==original_sessions
        print("ROL01_SCHEMA7_TO_8_CODE_ROLLBACK_PASS jobs=3 sessions=3 plan_metadata_preserved=True")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--old",required=True)
    args=p.parse_args();main(Path(args.old).resolve(),Path(__file__).resolve().parent)
