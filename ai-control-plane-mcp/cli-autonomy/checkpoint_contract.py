"""REC-01/02: strict, read-only checkpoint verification primitives.

A checkpoint is NOT permission to rerun a CLI or proof of exactly-once effects.
Only a locally qualified workload profile may later authorize recovery; the
expected identity and manifest digest must come from the trusted supervisor,
not from the workload's own checkpoint. Verify only in a quiescent private
directory. No scheduler mutations, automatic acknowledgment or resume here.
"""
from __future__ import annotations
import hashlib,json,os,re,stat
from pathlib import Path

MAX_FILES=32
MAX_FILE_BYTES=64*1024**2
MAX_TOTAL_BYTES=128*1024**2
MAX_MANIFEST_BYTES=32*1024
HEX=re.compile(r"[a-f0-9]{64}\Z")
ID=re.compile(r"[A-Za-z0-9_.:-]{1,128}\Z")
PART=re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}\Z")
DEVICES={"CON","PRN","AUX","NUL",*(f"COM{i}" for i in range(1,10)),*(f"LPT{i}" for i in range(1,10))}
IDENTITY={"job_id","session_id","native_session_id","workspace","adapter","profile","job_digest","input_sha256"}
class CheckpointRejected(ValueError):pass

def reject(reason):raise CheckpointRejected(reason)
def sha(value):return hashlib.sha256(value).hexdigest()
def canonical(obj):
    try:return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
    except (ValueError,TypeError,OverflowError):reject("invalid canonical record")
def hex64(v):return isinstance(v,str) and HEX.fullmatch(v) is not None
def identity(v):
    if not isinstance(v,dict) or set(v)!=IDENTITY:reject("identity fields mismatch")
    for k,x in v.items():
        if k in ("job_digest","input_sha256"):
            if not hex64(x):reject("invalid identity digest")
        elif k=="native_session_id" and x is None:continue
        elif not isinstance(x,str) or not ID.fullmatch(x):reject("invalid identity identifier")
    return dict(v)
def relative(name):
    if not isinstance(name,str) or len(name)>512:reject("invalid artifact path")
    parts=name.split("/")
    if any(not PART.fullmatch(p) or p.endswith(".") or p.split(".")[0].upper() in DEVICES or p.casefold() in {"credentials","secrets","config.json","id_rsa","id_ed25519"} for p in parts):reject("unsafe artifact path")
    return parts
def schema(m):
    if not isinstance(m,dict) or set(m)!={"version","identity","sequence","completed","total","artifacts"}:reject("manifest fields mismatch")
    if type(m["version"]) is not int or m["version"]!=1:reject("unknown checkpoint version")
    identity(m["identity"])
    n,t,s=m["completed"],m["total"],m["sequence"]
    if any(type(x) is not int for x in (n,t,s)) or not 0<=n<=t<=10**12 or t<1 or not 1<=s<=10**12:reject("invalid checkpoint counter")
    a=m["artifacts"]
    if not isinstance(a,list) or not 1<=len(a)<=MAX_FILES:reject("artifact count limit")
    paths=set();total=0
    for x in a:
        if not isinstance(x,dict) or set(x)!={"path","size","sha256"}:reject("artifact fields mismatch")
        relative(x["path"]);k=x["path"].casefold()
        if k in paths:reject("duplicate artifact path")
        paths.add(k)
        if type(x["size"]) is not int or not 0<=x["size"]<=MAX_FILE_BYTES or not hex64(x["sha256"]):reject("invalid artifact metadata")
        total+=x["size"]
    if total>MAX_TOTAL_BYTES or len(canonical(m))>MAX_MANIFEST_BYTES:reject("checkpoint size limit")
    return m
def manifest_digest(m):return sha(canonical(schema(m)))
def reparse(s):return bool(getattr(s,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",1024))
def inspect(p,directory):
    s=p.lstat()
    if reparse(s) or stat.S_ISLNK(s.st_mode):reject("link or reparse point")
    if directory:
        if not stat.S_ISDIR(s.st_mode):reject("non-directory ancestor")
    elif not stat.S_ISREG(s.st_mode) or s.st_nlink!=1:reject("non-regular or multiply linked artifact")
    return s
def fingerprint(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_nlink)
def root_check(root):
    p=Path(root)
    if not p.is_absolute() or ".." in p.parts:reject("private absolute root required")
    for a in [*reversed(p.parents),p]:inspect(a,True)
    return p
def windows_measure(p):
    # A no-follow Windows handle denies concurrent writes/deletes while hashing.
    # Compare two handle-derived identities, not lstat vs fstat timestamp rounding.
    import ctypes,msvcrt
    from ctypes import wintypes as w
    class Info(ctypes.Structure):
        _fields_=[("attrs",w.DWORD),("creation",w.FILETIME),("access",w.FILETIME),
                  ("write",w.FILETIME),("volume",w.DWORD),("size_hi",w.DWORD),
                  ("size_lo",w.DWORD),("links",w.DWORD),("index_hi",w.DWORD),("index_lo",w.DWORD)]
    k=ctypes.WinDLL("kernel32",use_last_error=True)
    k.CreateFileW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,w.LPVOID,w.DWORD,w.DWORD,w.HANDLE]
    k.CreateFileW.restype=w.HANDLE
    k.GetFileInformationByHandle.argtypes=[w.HANDLE,ctypes.POINTER(Info)]
    k.GetFileInformationByHandle.restype=w.BOOL
    k.CloseHandle.argtypes=[w.HANDLE]
    invalid=ctypes.c_void_p(-1).value
    def open_handle():
        h=k.CreateFileW(str(p),0x80000000,1,None,3,0x00200000,None)
        if h in (None,invalid):raise ctypes.WinError(ctypes.get_last_error())
        return h
    def info(h):
        v=Info()
        if not k.GetFileInformationByHandle(h,ctypes.byref(v)):raise ctypes.WinError(ctypes.get_last_error())
        size=(v.size_hi<<32)|v.size_lo
        if v.attrs&(0x10|0x400) or v.links!=1 or size>MAX_FILE_BYTES:reject("unsafe Windows handle")
        return (v.volume,v.index_hi,v.index_lo,size,v.write.dwHighDateTime,v.write.dwLowDateTime,v.links)
    handle=open_handle()
    try:
        original=info(handle)
        fd=msvcrt.open_osfhandle(handle,os.O_RDONLY|os.O_BINARY);handle=None
        try:
            h=hashlib.sha256();n=0
            while True:
                block=os.read(fd,1024*1024)
                if not block:break
                n+=len(block)
                if n>original[3] or n>MAX_FILE_BYTES:reject("artifact grew during verification")
                h.update(block)
            if n!=original[3] or info(msvcrt.get_osfhandle(fd))!=original:reject("artifact changed during verification")
            second=open_handle()
            try:
                if info(second)!=original:reject("artifact path replaced")
            finally:k.CloseHandle(second)
            return n,h.hexdigest()
        finally:os.close(fd)
    finally:
        if handle is not None:k.CloseHandle(handle)

def measure(root,name):
    """Hash a bounded regular file; check identity and metadata before/after.
    Caller must ensure a quiescent private root; this is not a sandbox for a
    concurrently hostile writer or an elevated process.
    """
    try:
        root=root_check(root);parts=relative(name);p=root
        ancestors=[(root,fingerprint(inspect(root,True)))]
        for part in parts[:-1]:
            p=p/part;ancestors.append((p,fingerprint(inspect(p,True))))
        p=p/parts[-1];before=inspect(p,False)
        if before.st_size>MAX_FILE_BYTES:reject("artifact size limit")
        if os.name=="nt":
            n,digest=windows_measure(p)
            for a,fp in ancestors:
                if fingerprint(inspect(a,True))!=fp:reject("ancestor changed during verification")
            return {"path":name,"size":n,"sha256":digest}
        fd=os.open(p,os.O_RDONLY|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_NONBLOCK",0)|getattr(os,"O_BINARY",0))
        try:
            initial=os.fstat(fd)
            if not stat.S_ISREG(initial.st_mode) or reparse(initial) or fingerprint(initial)!=fingerprint(before):reject("artifact identity changed")
            h=hashlib.sha256();n=0
            while True:
                block=os.read(fd,1024*1024)
                if not block:break
                n+=len(block)
                if n>MAX_FILE_BYTES or n>before.st_size:reject("artifact grew during verification")
                h.update(block)
            if n!=before.st_size or fingerprint(os.fstat(fd))!=fingerprint(before):reject("artifact changed during verification")
        finally:os.close(fd)
        if fingerprint(inspect(p,False))!=fingerprint(before):reject("artifact replaced")
        for a,fp in ancestors:
            if fingerprint(inspect(a,True))!=fp:reject("ancestor changed during verification")
        return {"path":name,"size":n,"sha256":h.hexdigest()}
    except OSError:reject("artifact inaccessible")
def verify(root,manifest,expected_identity,expected_digest):
    """Return evidence only; never mutate job state or grant recovery."""
    m=schema(manifest);expected=identity(expected_identity)
    if m["identity"]!=expected:reject("checkpoint identity mismatch")
    if not hex64(expected_digest) or manifest_digest(m)!=expected_digest:reject("checkpoint manifest digest mismatch")
    for a in m["artifacts"]:
        if measure(root,a["path"])!=a:reject("artifact hash or size mismatch")
    return {"verified":True,"manifest_sha256":expected_digest,"sequence":m["sequence"],
            "completed":m["completed"],"total":m["total"],"artifact_count":len(m["artifacts"]),
            "recovery_authorized":False}
