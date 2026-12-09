"""Real local non-root Linux namespace acceptance. No remote calls."""
import concurrent.futures,json,os,subprocess,tempfile,time
from pathlib import Path
from offline_namespace import run

def main():
    with tempfile.TemporaryDirectory(prefix="acp-isolation-qa-") as td:
        root=Path(td);repo=root/"repo";repo.mkdir();marker=root/"host-marker";marker.write_text("HOST_UNCHANGED")
        source=f'''import os,socket,time,json,ctypes,errno
from pathlib import Path
started=time.monotonic()
assert not Path("/mnt/d").exists()
assert not Path("/proc").exists()
assert not Path("/old").exists()
assert not Path("/run").exists()
assert not Path("/work/.git").exists()
assert not Path({str(marker)!r}).exists()
assert not Path("/etc/shadow").exists()
assert not os.environ.get("ACP_TEST_SECRET")
assert not os.environ.get("WSL_INTEROP")
libc=ctypes.CDLL(None,use_errno=True)
assert libc.mount(b"tmpfs",b"/tmp",b"tmpfs",0,None)==-1
assert ctypes.get_errno() in (errno.EPERM,errno.EACCES)
try:
    Path("/input/fixture.py").write_text("escape")
except OSError: pass
else: raise AssertionError("input mount writable")
assert not Path("/usr/acp-test-escape").exists()
Path("/usr/acp-test-escape").write_text("PRIVATE_RUNTIME_ONLY")
try:
    socket.create_connection(("192.0.2.1",9),timeout=.2)
except OSError: pass
else: raise AssertionError("network escape")
assert not Path("/work/private-marker").exists()
Path("/work/private-marker").write_text("PRIVATE")
time.sleep(.7)
assert Path("/work/private-marker").read_text()=="PRIVATE"
print(json.dumps(dict(status="ISOLATION_OK",started=started,finished=time.monotonic())))
'''
        (repo/"fixture.py").write_text(source)
        def git(*args):return subprocess.check_output(["git","-C",str(repo),*args],stderr=subprocess.DEVNULL,text=True).strip()
        git("init","-q");git("add","fixture.py");git("-c","user.name=ACP fixture","-c","user.email=fixture@example.invalid","commit","-qm","fixture")
        commit=git("rev-parse","HEAD")
        os.environ["ACP_TEST_SECRET"]="test-only"
        start=time.monotonic()
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            futures=[pool.submit(run,repo,commit,"fixture.py") for _ in range(2)]
            results=[f.result() for f in futures]
        print("NAMESPACE_RESULTS",results,flush=True)
        assert all(r["code"]==0 for r in results)
        evidence=[json.loads(r["output"]) for r in results]
        assert all(r["status"]=="ISOLATION_OK" for r in evidence)
        overlap=min(r["finished"] for r in evidence)-max(r["started"] for r in evidence)
        assert overlap>0, "No measured execution overlap"
        print("VERIFIED_OVERLAP_SECONDS",round(overlap,3),flush=True)
        assert not (repo/"private-marker").exists()
        assert marker.read_text()=="HOST_UNCHANGED"
        assert not Path("/usr/acp-test-escape").exists()
        assert git("status","--porcelain")==""
        print("OFFLINE_NAMESPACE_2_FIXTURES=PASS",round(time.monotonic()-start,3),flush=True)
if __name__=="__main__":main()
