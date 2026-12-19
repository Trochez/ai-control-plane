"""Opt-in ACP worktree provisioning/custody candidate.
Trusted local Git fixture only. No scheduler integration, command runner, merge,
push, force removal, automatic cleanup or post-launch replay.
"""
from __future__ import annotations
import contextlib
from dataclasses import dataclass
import os
from pathlib import Path
import re
import sqlite3
import stat
import subprocess
import uuid

IDENT=re.compile(r"[A-Za-z0-9_-]{1,64}")
SHA=re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
def exact_dir(value):
    p=Path(value)
    if not p.is_absolute() or ".." in p.parts:
        raise ValueError("Absolute canonical directory required")
    for item in [*reversed(p.parents),p]:
        st=item.lstat()
        if stat.S_ISLNK(st.st_mode) or getattr(st,"st_file_attributes",0)&1024:
            raise ValueError("Symlink or reparse directory rejected")
        if not stat.S_ISDIR(st.st_mode):
            raise ValueError("Directory required")
    return p.resolve(strict=True)
def overlap(a,b):
    a,b=os.path.normcase(str(a)),os.path.normcase(str(b))
    try:return os.path.commonpath([a,b]) in (a,b)
    except ValueError:return False
def key(value):
    if not isinstance(value,str) or not IDENT.fullmatch(value):
        raise ValueError("Invalid node/job identifier")
    return value
@dataclass(frozen=True)
class Lease:
    node: str
    job: str
    path: Path
    commit: str
    state: str

class Provisioner:
    def __init__(self,repo,base,git_exe):
        self.repo=exact_dir(repo)
        self.base=exact_dir(base)
        if overlap(self.repo,self.base):
            raise ValueError("Source and dedicated worktree root overlap")
        self.git_exe=Path(git_exe).resolve(strict=True)
        if not self.git_exe.is_file():
            raise ValueError("Reviewed Git executable required")
        if Path(self.git(self.repo,"rev-parse","--show-toplevel")).resolve()!=self.repo:
            raise ValueError("Source must be exact Git root")
        self.dbpath=self.base/"custody.sqlite3"
        if self.dbpath.exists() or self.dbpath.is_symlink():
            s=self.dbpath.lstat()
            if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or getattr(s,"st_file_attributes",0)&1024:
                raise ValueError("Unsafe registry")
        with self.transaction() as d:
            d.execute("CREATE TABLE IF NOT EXISTS root_identity(repo TEXT NOT NULL,base TEXT NOT NULL)")
            row=d.execute("SELECT repo,base FROM root_identity").fetchone()
            identity=(str(self.repo),str(self.base))
            if row is None:d.execute("INSERT INTO root_identity VALUES(?,?)",identity)
            elif tuple(row)!=identity:raise ValueError("Registry scope mismatch")
            d.execute("""CREATE TABLE IF NOT EXISTS leases(
                node TEXT PRIMARY KEY,job TEXT UNIQUE NOT NULL,path TEXT UNIQUE NOT NULL,
                commit_sha TEXT NOT NULL,state TEXT NOT NULL)""")
    def git(self,cwd,*args):
        # Fixed internal argv only. No arbitrary user command or shell.
        env={k:v for k,v in os.environ.items() if not k.upper().startswith("GIT_")}
        env["GIT_TERMINAL_PROMPT"]="0"
        r=subprocess.run([str(self.git_exe),"-C",str(cwd),*args],shell=False,
                         capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=30,env=env)
        if r.returncode:
            raise RuntimeError("Git command failed: "+args[0])
        return r.stdout.strip()
    @contextlib.contextmanager
    def transaction(self):
        with contextlib.closing(sqlite3.connect(self.dbpath,timeout=5,isolation_level=None)) as d:
            d.row_factory=sqlite3.Row
            d.execute("BEGIN IMMEDIATE")
            try:
                yield d
                d.commit()
            except BaseException:
                d.rollback()
                raise
    def row(self,r):
        return Lease(r["node"],r["job"],Path(r["path"]),r["commit_sha"],r["state"])
    def verify(self,lease):
        p=exact_dir(lease.path)
        if p.parent!=self.base:
            raise ValueError("Worktree path escaped approved root")
        if Path(self.git(p,"rev-parse","--show-toplevel")).resolve()!=p:
            raise ValueError("Git worktree root mismatch")
        if Path(self.git(p,"rev-parse","--path-format=absolute","--git-common-dir")).resolve()!=Path(self.git(self.repo,"rev-parse","--path-format=absolute","--git-common-dir")).resolve():
            raise ValueError("Git common directory mismatch")
        if self.git(p,"rev-parse","HEAD")!=lease.commit:
            raise ValueError("Worktree baseline mismatch")
        if self.git(p,"status","--porcelain","--untracked-files=all"):
            raise ValueError("Worktree dirty before admission")
    def provision(self,node,job,commit):
        node,job=key(node),key(job)
        if not isinstance(commit,str) or not SHA.fullmatch(commit):
            raise ValueError("Pinned full commit SHA required")
        if self.git(self.repo,"rev-parse","--verify",commit+"^{commit}")!=commit:
            raise ValueError("Unknown commit")
        with self.transaction() as d:
            row=d.execute("SELECT * FROM leases WHERE node=?",(node,)).fetchone()
            if row:
                lease=self.row(row)
                if lease.job!=job or lease.commit!=commit:
                    raise ValueError("Immutable lease conflict")
                if lease.state!="READY":
                    raise ValueError("Existing lease not safely reusable; reconcile manually")
                self.verify(lease)
                return lease
            if d.execute("SELECT 1 FROM leases WHERE job=?",(job,)).fetchone():
                raise ValueError("Job already bound")
            if self.git(self.repo,"status","--porcelain","--untracked-files=all"):
                raise ValueError("Dirty source rejected")
            path=self.base/("wt-"+uuid.uuid4().hex)
            if path.exists() or path.is_symlink():
                raise ValueError("Worktree path exists")
            d.execute("INSERT INTO leases VALUES(?,?,?,?,'RESERVED')",(node,job,str(path),commit))
        # Persist reservation before the non-transactional Git effect. On failure,
        # retain reservation + files; never automatically remove or retry.
        lease=Lease(node,job,path,commit,"RESERVED")
        try:
            self.git(self.repo,"worktree","add","--detach",str(path),commit)
            self.verify(lease)
        except BaseException:
            with self.transaction() as d:d.execute("UPDATE leases SET state='UNCERTAIN' WHERE node=? AND state='RESERVED'",(node,))
            raise
        with self.transaction() as d:
            if d.execute("UPDATE leases SET state='READY' WHERE node=? AND state='RESERVED'",(node,)).rowcount!=1:
                raise RuntimeError("Reservation changed")
        return Lease(node,job,path,commit,"READY")
    def claim(self,node,job):
        node,job=key(node),key(job)
        with self.transaction() as d:
            row=d.execute("SELECT * FROM leases WHERE node=? AND job=?",(node,job)).fetchone()
            if not row or row["state"]!="READY":
                raise ValueError("Lease unavailable; manual reconciliation required")
            lease=self.row(row)
            self.verify(lease)
            if d.execute("UPDATE leases SET state='CLAIMED' WHERE node=? AND job=? AND state='READY'",(node,job)).rowcount!=1:
                raise ValueError("Claim conflict")
        # Caller owns a claim, not permission to run arbitrary commands.
        # A claimed lease is intentionally not auto-released.
        return Lease(node,job,lease.path,lease.commit,"CLAIMED")
