"""Persistent local-only research grants; no arbitrary command execution."""
import hashlib, json, os, re, tempfile, time, shutil, stat
from pathlib import Path, PureWindowsPath

OPERATIONS = frozenset(("read","write","python-test","train-offline","binance-history","process-own"))
PROTECTED = frozenset((".git",".env",".ssh",".aws",".kube",".azure","credentials","config.json","id_rsa","id_ed25519"))
MAX_BYTES = 1048576

def _policy_path(config, workspace):
    if workspace not in config["workspaces"] or not re.fullmatch(r"[A-Za-z0-9_-]{1,40}",workspace):
        raise PermissionError("Unknown workspace")
    return Path(config["state_dir"]).resolve(strict=True)/"research-policies"/(workspace+".json")

def local_change(config, workspace, operations=None, hours=None, revoke=False):
    """Call ONLY from interactive local CLI, never exposed as an MCP tool."""
    path = _policy_path(config,workspace)
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if path.is_symlink(): raise PermissionError("Symlinked policy")
    if revoke:
        path.unlink(missing_ok=True)
        return {"workspace":workspace,"active":False}
    if not isinstance(operations,list) or not operations or len(set(operations))!=len(operations) or set(operations)-OPERATIONS:
        raise ValueError("Invalid operations")
    if type(hours) is not int or not 1<=hours<=720: raise ValueError("Duration must be 1..720 hours")
    payload={"schema":1,"workspace":workspace,"root":str(Path(config["workspaces"][workspace]).resolve(strict=True)),
             "enabled":True,"expires_at":time.time()+hours*3600,"operations":operations}
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,delete=False) as f:
        os.chmod(f.name,0o600)
        json.dump(payload,f)
        f.flush();os.fsync(f.fileno())
        tmp=f.name
    os.replace(tmp,path)
    return {"workspace":workspace,"active":True,"operations":operations,"expires_at":payload["expires_at"]}

def check(config, workspace, operation, relative=None):
    if operation not in OPERATIONS: raise PermissionError("Operation denied")
    path=_policy_path(config,workspace)
    if path.is_symlink() or not path.is_file(): raise PermissionError("No active grant")
    p=json.loads(path.read_text(encoding="utf-8"))
    root=Path(config["workspaces"][workspace]).resolve(strict=True)
    if p.get("schema")!=1 or p.get("workspace")!=workspace or p.get("root")!=str(root) or p.get("enabled") is not True:
        raise PermissionError("Invalid grant")
    if not isinstance(p.get("expires_at"),(float,int)) or p["expires_at"]<=time.time(): raise PermissionError("Expired grant")
    if not isinstance(p.get("operations"),list) or set(p["operations"])-OPERATIONS or operation not in p["operations"]:
        raise PermissionError("Operation not granted")
    if relative is None: return p
    if not isinstance(relative,str) or not relative or len(relative)>4096 or chr(92) in relative or chr(0) in relative:
        raise PermissionError("Invalid path")
    # Windows considers a drive-relative or rooted path (e.g. /etc/passwd)
    # non-absolute in some cases, yet joining it can escape the workspace.
    # Reject both POSIX and Windows anchors regardless of the running OS.
    part=Path(relative)
    if relative.startswith("/") or PureWindowsPath(relative).anchor or part.anchor or any(v in (".","..") or v.lower() in PROTECTED for v in relative.split("/")):
        raise PermissionError("Protected or absolute path")
    if any(":" in v or v.endswith((" ", ".")) or PureWindowsPath(v).is_reserved() for v in part.parts):
        raise PermissionError("Ambiguous path component")
    current=root
    for component in part.parts:
        current=current/component
        if current.is_symlink() or (hasattr(current,"is_junction") and current.is_junction()):
            raise PermissionError("Linked paths denied")
        if current.exists():
            st=current.lstat()
            if getattr(st,"st_file_attributes",0)&1024:
                raise PermissionError("Reparse points denied")
            if stat.S_ISREG(st.st_mode) and st.st_nlink!=1:
                raise PermissionError("Hard-linked files denied")
    try:
        resolved=(root/part).resolve()
    except (OSError, RuntimeError, ValueError) as exc:
        raise PermissionError("Invalid resolved path") from exc
    if root not in resolved.parents: raise PermissionError("Outside root")
    if any(v.lower() in PROTECTED or v.lower().startswith(".env.") for v in resolved.relative_to(root).parts):
        raise PermissionError("Protected path")
    return resolved

def grants(config):
    out={}
    for w in config["workspaces"]:
        try:
            p=check(config,w, next(iter(json.loads(_policy_path(config,w).read_text(encoding="utf-8")).get("operations",[])), ""))
            out[w]={"active":True,"operations":p["operations"],"expires_at":p["expires_at"]}
        except (ValueError, OSError, PermissionError, KeyError, TypeError, AttributeError):
            out[w]={"active":False}
    return out

def read(config, workspace, path):
    p=check(config,workspace,"read",path)
    if not p.is_file() or p.stat().st_size>MAX_BYTES: raise PermissionError("File is not an allowed small regular file")
    return {"path":path,"content":p.read_text(encoding="utf-8")}

def write(config, workspace, path, content, expected_sha256):
    p=check(config,workspace,"write",path)
    if not isinstance(content,str) or len(content.encode("utf-8"))>MAX_BYTES: raise ValueError("Invalid size")
    if not isinstance(expected_sha256,str) or not re.fullmatch(r"[a-f0-9]{64}|CREATE",expected_sha256):
        raise ValueError("Expected SHA or CREATE required")
    if not p.parent.is_dir(): raise PermissionError("Parent does not exist")
    if p.exists():
        if not p.is_file() or expected_sha256=="CREATE" or hashlib.sha256(p.read_bytes()).hexdigest()!=expected_sha256:
            raise PermissionError("File mismatch")
    elif expected_sha256!="CREATE": raise PermissionError("Missing file")
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
        f.write(content.encode("utf-8"));f.flush();os.fsync(f.fileno());tmp=f.name
    try:
        check(config,workspace,"write",path)
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
    return {"path":path,"sha256":hashlib.sha256(content.encode("utf-8")).hexdigest()}

def binance_spec(config,workspace,url):
    """Validate intent; no network download in privileged bridge process."""
    from urllib.parse import urlsplit
    check(config,workspace,"binance-history")
    if not isinstance(url,str) or len(url)>2000: raise ValueError("Invalid URL")
    u=urlsplit(url)
    if u.scheme!="https" or u.netloc!="data.binance.vision" or u.query or u.fragment:
        raise PermissionError("Host denied")
    if not re.fullmatch(r"/data/(?:spot|futures/(?:um|cm))/(?:daily|monthly)/(?:aggTrades|trades|klines)/[A-Za-z0-9_./-]+\.zip",u.path) or ".." in u.path.split("/"):
        raise PermissionError("Archive path denied")
    return {"authorized_url":url,"execution":"REQUIRES_ISOLATED_DOWNLOADER"}

def execute(config,workspace,script,operation,timeout=60):
    check(config,workspace,operation,script)
    if operation not in ("python-test","train-offline") or type(timeout) is not int or not 1<=timeout<=600:
        raise ValueError("Invalid execution")
    # Executing arbitrary Python under the same bridge identity defeats path confinement.
    raise PermissionError("OS-level sandbox has not been configured: fail closed")

def log_tail(config, workspace, path, max_bytes=12000):
    p=check(config,workspace,"read",path)
    if type(max_bytes) is not int or not 1<=max_bytes<=65536:
        raise ValueError("Invalid log size")
    if p.suffix.lower() not in (".log",".txt",".out",".err") or not p.is_file():
        raise PermissionError("Expected a regular log file")
    with p.open("rb") as f:
        f.seek(0,2); size=f.tell(); f.seek(max(0,size-max_bytes))
        data=f.read(max_bytes).decode("utf-8","replace")
    data=re.sub(r"(?i)(?:sk-[\w-]{12,}|nvapi-[\w-]+|(?:authorization|api[_-]?key|token|password|secret)\s*[:=]\s*(?:bearer\s+)?[^\s,;]+)", "[REDACTED]", data)
    return {"path":path,"tail":data,"size":size,"truncated":size>max_bytes}

def checkpoint_status(config, workspace, directory):
    p=check(config,workspace,"read",directory)
    if not p.is_dir(): return {"exists":False}
    count=0; scanned=0; truncated=False
    slots=check(config,workspace,"read",directory+"/slots")
    if slots.is_dir():
        with os.scandir(slots) as entries:
            for e in entries:
                scanned+=1
                if scanned>10000: truncated=True; break
                if e.name.endswith(".json") and e.is_file(follow_symlinks=False):
                    try:
                        check(config,workspace,"read",directory+"/slots/"+e.name)
                        count+=1
                    except (PermissionError,ValueError,OSError): pass
    manifest=check(config,workspace,"read",directory+"/manifest.json")
    return {"exists":True,"slots":count,"truncated":truncated,"manifest_exists":manifest.is_file()}

def resource_snapshot(config,workspace):
    check(config,workspace,"process-own")
    disk=shutil.disk_usage(config["workspaces"][workspace])
    return {"workspace":workspace,"scope":"bridge host; not WSL or remote SSH",
            "logical_cpus":os.cpu_count(),"disk":{"total":disk.total,"used":disk.used,"free":disk.free},
            "load":list(os.getloadavg()) if hasattr(os,"getloadavg") else None}
