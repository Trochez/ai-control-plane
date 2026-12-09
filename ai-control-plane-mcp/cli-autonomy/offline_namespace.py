"""Experimental offline WSL/Linux namespace fixture. Not a remote MCP execution tool.
Only runs a named Python file from a bounded immutable Git commit snapshot.
No host workspace write access, host credentials, network or implicit integration.
This is NOT qualification for arbitrary online Forge/Pax or hard CPU/process quotas.
"""
import argparse, contextlib, io, os, re, shutil, subprocess, sys, sysconfig, tarfile, tempfile, time
from pathlib import Path, PurePosixPath
MAX_BYTES=16*1024**2
MAX_FILES=1024
SETUP=r'''
set -eu
root="$1"; input="$2"; script="$3"; runtime="$4"
mount --make-rprivate /
mount -t tmpfs -o size=128m,nosuid,nodev tmpfs "$root"
cp -R "$runtime/." "$root/"
mkdir "$root/work" "$root/old" "$root/tmp"
cp -R "$input/." "$root/work/"
cd "$root"
pivot_root . old
/usr/bin/python3 -I -B -c 'import ctypes,os; c=ctypes.CDLL(None,use_errno=True); c.umount2.argtypes=[ctypes.c_char_p,ctypes.c_int]; r=c.umount2(b"/old",2); assert r==0, os.strerror(ctypes.get_errno()); os.rmdir("/old")'
cd /work
umask 077
ulimit -f 16384
ulimit -t 15
ulimit -n 32
ulimit -v 524288
exec /usr/bin/setpriv --no-new-privs --bounding-set=-all --inh-caps=-all --ambient-caps=-all /usr/bin/env -i PATH=/usr/bin HOME=/tmp TMPDIR=/tmp LANG=C.UTF-8 PYTHONIOENCODING=utf-8 /usr/bin/python3 -I -B "$script"
'''
def relative(name):
    p=PurePosixPath(name)
    if p.is_absolute() or not p.parts or any(x in (".","..",".git") or "\\" in x or ":" in x or x.casefold()==".git" for x in p.parts):raise ValueError("Unsafe archive path")
    return p
def extract(data,dest):
    count=total=0
    with tarfile.open(fileobj=io.BytesIO(data),mode="r:") as t:
        for m in t:
            p=relative(m.name);count+=1
            if count>MAX_FILES:raise ValueError("Snapshot file limit")
            x=dest.joinpath(*p.parts)
            if m.isdir():x.mkdir(parents=True,exist_ok=True);continue
            if not m.isfile():raise ValueError("Links/special files are not supported")
            total+=m.size
            if total>MAX_BYTES:raise ValueError("Snapshot size limit")
            x.parent.mkdir(parents=True,exist_ok=True)
            with t.extractfile(m) as f,x.open("xb") as out:shutil.copyfileobj(f,out)
def runtime_copy(dest):
    """Copy only root-owned distro Python runtime, not host mounts or user libraries."""
    py=Path("/usr/bin/python3").resolve()
    std=Path(sysconfig.get_path("stdlib")).resolve()
    if not py.is_relative_to("/usr/bin") or not std.is_relative_to("/usr/lib") or not std.name.startswith("python3."):raise ValueError("System Python runtime required")
    def trusted(p):
        p=Path(p).resolve(strict=True)
        if not p.is_file() or p.stat().st_uid!=0 or p.stat().st_mode&0o022:raise ValueError("Runtime file not trusted")
        return p
    def put(src,target):
        src=trusted(src);out=dest.joinpath(*Path(target).parts[1:])
        if not out.exists():
            out.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,out)
        return out
    binaries=[py,Path("/usr/bin/setpriv"),Path("/usr/bin/env")]
    put(py,"/usr/bin/python3")
    for b in binaries[1:]:put(b,b)
    extensions=[]
    for base,dirs,files in os.walk(std,followlinks=False):
        dirs[:]=[d for d in dirs if d not in ("__pycache__","site-packages","dist-packages") and not (Path(base)/d).is_symlink()]
        for name in files:
            p=Path(base)/name
            if p.is_symlink() or not p.is_file() or p.suffix==".pyc":continue
            put(p,p)
            if p.suffix==".so":extensions.append(p)
    # ldd is used only on validated distro-owned binaries/extensions, never on project files.
    deps=set()
    for b in binaries+extensions:
        result=subprocess.run(["/usr/bin/ldd",str(trusted(b))],capture_output=True,text=True,timeout=3,check=True,env={"PATH":"/usr/bin:/bin","LC_ALL":"C"})
        if "not found" in result.stdout:raise ValueError("Runtime dependency missing")
        for line in result.stdout.splitlines():
            m=re.search(r"(?:=>\s+|^\s*)(/[^\s]+)",line)
            if m:deps.add(m[1])
    for path in deps:
        if not path.startswith(("/lib/","/lib64/","/usr/lib/")):raise ValueError("Unexpected runtime dependency")
        put(path,path)
    if sum(p.stat().st_size for p in dest.rglob("*") if p.is_file())>90*1024**2:raise ValueError("Runtime exceeds private filesystem budget")

def run(repo,commit,script):
    if os.name!="posix" or os.geteuid()==0:raise ValueError("Requires local nonroot Linux/WSL operator")
    if not re.fullmatch("[0-9a-f]{40}",commit):raise ValueError("Exact Git commit SHA required")
    script=str(relative(script))
    if not script.endswith(".py"):raise ValueError("Python snapshot entry required")
    # No shell interpolation of repository paths, commit or script.
    with tempfile.TemporaryDirectory(prefix="acp-namespace-") as td:
        root=Path(td);source=root/"input";source.mkdir();sandbox=root/"root";sandbox.mkdir();runtime=root/"runtime";runtime.mkdir()
        p=subprocess.Popen(["/usr/bin/git","-C",str(Path(repo).resolve()),"archive","--format=tar",commit],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,start_new_session=True)
        try:
            import selectors
            sel=selectors.DefaultSelector();sel.register(p.stdout,selectors.EVENT_READ);data=bytearray();deadline=time.monotonic()+10
            while True:
                left=deadline-time.monotonic()
                if left<=0 or not sel.select(left):raise TimeoutError("Git archive timeout")
                chunk=os.read(p.stdout.fileno(),65536)
                if not chunk:break
                data.extend(chunk)
                if len(data)>MAX_BYTES+1024*1024:raise ValueError("Archive limit")
            if p.wait(timeout=3):raise ValueError("Git archive failed")
        finally:
            if p.poll() is None:p.kill();p.wait()
            p.stdout.close()
        extract(bytes(data),source)
        if not source.joinpath(*relative(script).parts).is_file():raise ValueError("Snapshot entry absent")
        runtime_copy(runtime)
        command=["/usr/bin/unshare","--user","--map-root-user","--mount","--pid","--net","--ipc","--uts","--fork","--kill-child=SIGKILL","/bin/sh","-c",SETUP,"acp-isolate",str(sandbox),str(source),script,str(runtime)]
        # Use a separate process group and a bounded output reader. No inherited host env/FDs.
        p=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
          env={"PATH":"/usr/sbin:/usr/bin:/sbin:/bin","LANG":"C.UTF-8"},start_new_session=True,close_fds=True,cwd=td)
        out=bytearray()
        try:
            import selectors
            sel=selectors.DefaultSelector();sel.register(p.stdout,selectors.EVENT_READ);deadline=time.monotonic()+20
            while True:
                left=deadline-time.monotonic()
                if left<=0 or not sel.select(left):raise TimeoutError("Namespace fixture timeout")
                chunk=os.read(p.stdout.fileno(),8192)
                if not chunk:break
                out.extend(chunk)
                if len(out)>65536:raise ValueError("Fixture output limit")
            code=p.wait(timeout=3)
            return {"code":code,"output":out.decode("utf-8","replace"),"scope":"offline namespace snapshot only"}
        finally:
            if p.poll() is None:
                import signal
                os.killpg(p.pid,signal.SIGKILL);p.wait()
            p.stdout.close()
if __name__=="__main__":
    import json
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--repo",required=True);a.add_argument("--commit",required=True);a.add_argument("--script",required=True);p=a.parse_args()
    result=run(p.repo,p.commit,p.script);print(json.dumps(result));sys.exit(0 if result["code"]==0 else 1)
