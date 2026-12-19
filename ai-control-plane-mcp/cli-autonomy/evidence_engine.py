"""Deterministic bounded evidence capture/validation. No CLI or model calls.
Approved path+hash+line ranges supplied by local policy, never by RPC caller.
Not a defense against a hostile process with the same OS permissions.
"""
import hashlib,json,os,re,stat
from pathlib import Path,PurePosixPath
MAX_BYTES=128000
MAX_EXCERPT_CHARS=5900
MAX_FILES=8
HEX=re.compile(r"[0-9a-f]{64}")
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)
def digest(v):return hashlib.sha256(canonical(v).encode("utf-8")).hexdigest()
def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("Duplicate JSON key")
        d[k]=v
    return d
def decode(s):
    if not isinstance(s,str) or len(s)>262144:raise ValueError("Invalid JSON length")
    return json.loads(s,object_pairs_hook=unique,parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite JSON")))
def clean_path(name):
    if not isinstance(name,str) or len(name)>240 or not re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*",name):raise ValueError("Invalid evidence path")
    p=PurePosixPath(name)
    if any(x in (".","..") or x.endswith(".") or x.upper().split(".")[0] in {"CON","PRN","AUX","NUL",*[f"COM{i}" for i in range(1,10)],*[f"LPT{i}" for i in range(1,10)]} for x in name.split("/")):raise ValueError("Unsafe evidence path")
    return p
def checked(st,is_dir):
    if stat.S_ISLNK(st.st_mode) or getattr(st,"st_file_attributes",0)&1024 or not (stat.S_ISDIR(st.st_mode) if is_dir else stat.S_ISREG(st.st_mode)):
        raise ValueError("Linked or unexpected evidence path")
    if not is_dir and st.st_nlink!=1:raise ValueError("Hardlinked evidence rejected")
def identity(st):return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
def compatible(before,opened):
    # Windows lstat can omit a volume/inode field that fstat supplies.
    # Compare available identities and common size/mtime, then require exact
    # stability within each stat family and pinned content hash.
    if os.name!="nt":return identity(before)==identity(opened)
    return (before.st_size==opened.st_size and before.st_mtime_ns==opened.st_mtime_ns
        and (not before.st_dev or not opened.st_dev or before.st_dev==opened.st_dev)
        and (not before.st_ino or not opened.st_ino or before.st_ino==opened.st_ino))
def read(root,name):
    root=Path(root)
    if not root.is_absolute() or ".." in root.parts:raise ValueError("Absolute evidence root required")
    for p in [*reversed(root.parents),root]:checked(p.lstat(),True)
    p=root
    for i,part in enumerate(clean_path(name).parts):
        p=p/part;checked(p.lstat(),i<len(clean_path(name).parts)-1)
    before=p.lstat()
    if before.st_size>MAX_BYTES:raise ValueError("Evidence too large")
    with p.open("rb") as f:
        opened=os.fstat(f.fileno());checked(opened,False)
        if not compatible(before,opened):raise ValueError("Evidence identity changed")
        raw=f.read(MAX_BYTES+1)
        after=os.fstat(f.fileno())
    if len(raw)>MAX_BYTES or identity(opened)!=identity(after) or identity(before)!=identity(p.lstat()) or len(raw)!=before.st_size:raise ValueError("Evidence changed during capture")
    if p.resolve(strict=True)!=p:raise ValueError("Evidence path changed")
    text=raw.decode("utf-8-sig")
    if "\x00" in text:raise ValueError("Binary evidence")
    return raw,text.splitlines()
def capture(root,approved,ranges):
    if not isinstance(approved,dict) or not 1<=len(approved)<=MAX_FILES or set(approved)!=set(ranges):raise ValueError("Invalid evidence policy")
    files=[];chars=0
    for i,(name,want) in enumerate(approved.items(),1):
        if not isinstance(want,str) or not HEX.fullmatch(want):raise ValueError("Expected SHA256 required")
        raw,lines=read(root,name);actual=hashlib.sha256(raw).hexdigest()
        if actual!=want:raise ValueError("Evidence hash drift: "+name)
        selected=[]
        for a,b in ranges[name]:
            if type(a) is not int or type(b) is not int or not 1<=a<=b<=len(lines):raise ValueError("Invalid evidence line range")
            selected.extend(range(a,b+1))
        if not selected or selected!=sorted(set(selected)):raise ValueError("Unordered or overlapping ranges")
        excerpts=[[n,lines[n-1]] for n in selected]
        chars+=sum(len(s)+16 for _,s in excerpts)
        if chars>MAX_EXCERPT_CHARS:raise ValueError("Evidence excerpt budget exceeded")
        files.append({"id":"F"+str(i),"path":name,"sha256":actual,"bytes":len(raw),"line_count":len(lines),"excerpts":excerpts})
    return {"version":1,"files":files}
def validate_manifest(m,approved,ranges):
    if not isinstance(m,dict) or set(m)!={"version","files"} or m["version"]!=1 or not isinstance(m["files"],list) or len(m["files"])!=len(approved):raise ValueError("Invalid manifest")
    for i,(f,(name,want)) in enumerate(zip(m["files"],approved.items()),1):
        if not isinstance(f,dict) or set(f)!={"id","path","sha256","bytes","line_count","excerpts"} or f["id"]!="F"+str(i) or f["path"]!=name or f["sha256"]!=want or type(f["bytes"]) is not int or not 0<=f["bytes"]<=MAX_BYTES or type(f["line_count"]) is not int or f["line_count"]<1:raise ValueError("Manifest file identity mismatch")
        expected=[n for a,b in ranges[name] for n in range(a,b+1)]
        if not isinstance(f["excerpts"],list) or len(f["excerpts"])!=len(expected):raise ValueError("Manifest excerpt mismatch")
        for pair,n in zip(f["excerpts"],expected):
            if not isinstance(pair,list) or len(pair)!=2 or type(pair[0]) is not int or pair[0]!=n or n>f["line_count"] or not isinstance(pair[1],str):raise ValueError("Invalid manifest excerpt")
    if sum(len(s)+16 for f in m["files"] for _,s in f["excerpts"])>MAX_EXCERPT_CHARS:raise ValueError("Excerpt budget exceeded")
def validate_findings(answer,m,marker):
    """Structural/evidence validation, NOT semantic or architectural approval."""
    a=decode(answer)
    if not isinstance(a,dict) or set(a)!={"marker","findings"} or a["marker"]!=marker or not isinstance(a["findings"],list) or len(a["findings"])!=3:raise ValueError("Invalid analysis schema")
    refs={f["id"]:{n:s for n,s in f["excerpts"]} for f in m["files"]}
    used=set();texts=set()
    for f in a["findings"]:
        if not isinstance(f,dict) or set(f)!={"analysis","file","line","quote"} or not isinstance(f["analysis"],str) or not 25<=len(f["analysis"].strip())<=1200 or f["analysis"].strip() in texts or not isinstance(f["file"],str) or type(f["line"]) is not int or not isinstance(f["quote"],str) or not 8<=len(f["quote"].strip())<=240:raise ValueError("Invalid finding")
        if f["quote"] not in refs.get(f["file"],{}).get(f["line"],""):raise ValueError("Unsupported evidence quote")
        texts.add(f["analysis"].strip());used.add(f["file"])
    if used!=set(refs):raise ValueError("Both files must be cited")
    return a
