"""Locally registered, fixed offline profiles. No caller-defined commands or host mounts."""
import hashlib
import base64
import time
import json
import os
import re
import resource
import signal
import stat
import subprocess
import tempfile
from pathlib import Path

BWRAP = Path('/usr/bin/bwrap')
MAX_OUTPUT = 1024 * 1024

def trusted_rootfs(fs):
    return fs.stat().st_uid==0 and not fs.stat().st_mode&0o022

def profile(cfg, root, name):
    if root not in cfg.roots or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}',name):
        raise PermissionError('Unknown root or profile')
    path=cfg.state_dir/'offline-profiles.json'
    if path.is_symlink() or not path.is_file():
        raise PermissionError('No locally registered offline profiles')
    st=path.stat()
    if st.st_uid!=os.getuid() or st.st_mode&0o077 or st.st_nlink!=1:
        raise PermissionError('Offline profile registry must be private and locally owned')
    p=json.loads(path.read_text())[name]
    if p['root']!=root or p['operation'] not in ('python-test','train-offline'):
        raise PermissionError('Profile scope mismatch')
    # Only local operator defines all paths and the exact entry point.
    fs=Path(p['rootfs']).resolve(strict=True)
    source=Path(p['input']).resolve(strict=True)
    if not trusted_rootfs(fs):
        raise PermissionError('Rootfs must be operator-owned and not group/other writable')
    if fs==Path('/') or source==Path('/') or not fs.is_dir() or not source.is_dir():
        raise PermissionError('Dedicated rootfs and curated inputs required')
    if not source.is_relative_to(cfg.roots[root]) or source==cfg.roots[root]:
        raise PermissionError('Input must be a narrow subdirectory of the granted root')
    if any(fs==r or fs.is_relative_to(r) or r.is_relative_to(fs) for r in cfg.roots.values()):
        raise PermissionError('Rootfs must not overlap exposed roots')
    if source.is_relative_to(fs) or fs.is_relative_to(source):
        raise PermissionError('Rootfs and input overlap')
    if cfg.state_dir.is_relative_to(source) or source.is_relative_to(cfg.state_dir):
        raise PermissionError('Input overlaps control state')
    script=p['script']
    if not isinstance(script,str) or not re.fullmatch(r'[A-Za-z0-9_/-]+\.py',script) or any(x in ('','..','.') for x in script.split('/')):
        raise PermissionError('Invalid fixed entry point')
    entry=source/script
    if entry.is_symlink() or not entry.is_file() or not entry.resolve().is_relative_to(source):
        raise PermissionError('Entry point must be a regular input file')
    if hashlib.sha256(entry.read_bytes()).hexdigest()!=p['sha256']:
        raise PermissionError('Entry point changed since registration')
    timeout=p.get('timeout',60)
    if type(timeout) is not int or not 1<=timeout<=600:
        raise PermissionError('Timeout outside 1..600 seconds')
    return p,fs,source,script,timeout

def command(fs,source,script):
    # No network, host home, host /proc, Docker socket, host credentials or writable host mounts.
    return [str(BWRAP),'--unshare-all','--die-with-parent','--new-session','--cap-drop','ALL',
            '--ro-bind',str(fs),'/', '--proc','/proc','--dev','/dev',
            '--size','67108864','--tmpfs','/tmp','--size','67108864','--tmpfs','/output',
            '--ro-bind',str(source),'/input','--chdir','/input','--clearenv',
            '--setenv','PATH','/usr/bin:/bin','--setenv','HOME','/tmp','--setenv','LANG','C.UTF-8',
            '--setenv','PYTHONDONTWRITEBYTECODE','1','--setenv','OMP_NUM_THREADS','1',
            '--','/usr/bin/python3','-I','-B','/input/'+script]

def _limits():
    resource.setrlimit(resource.RLIMIT_FSIZE,(MAX_OUTPUT,MAX_OUTPUT))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    resource.setrlimit(resource.RLIMIT_CPU,(600,600))
    resource.setrlimit(resource.RLIMIT_NPROC,(64,64))
    resource.setrlimit(resource.RLIMIT_NOFILE,(128,128))

def run(cfg,store,root,name):
    if os.getuid()==0:
        raise PermissionError('Offline executor must not run as root')
    p,fs,source,script,timeout=profile(cfg,root,name)
    store.require_grant('research-run',root)
    if not BWRAP.is_file() or BWRAP.is_symlink() or BWRAP.stat().st_uid!=0 or BWRAP.stat().st_mode&0o6022:
        raise PermissionError('Trusted non-setuid bubblewrap unavailable')
    # Avoid executing code if the operator has not separately qualified this profile.
    if p.get('qualified') is not True:
        raise PermissionError('Local sandbox qualification required')
    with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
        # preexec_fn is unsafe in a threaded server; use a fixed prlimit wrapper instead.
        limiter=Path('/usr/bin/prlimit')
        if not limiter.is_file() or limiter.stat().st_uid!=0 or limiter.stat().st_mode&0o6022:
            raise PermissionError('Trusted prlimit unavailable')
        argv=[str(limiter),'--fsize=1048576:1048576','--core=0:0','--as=2147483648:2147483648',
              '--cpu=600:600','--nproc=64:64','--nofile=128:128','--',*command(fs,source,script)]
        proc=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=out,stderr=err,
                              start_new_session=True,env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8'})
        try:
            deadline=time.monotonic()+timeout
            while True:
                store.require_grant('research-run',root)
                remaining=deadline-time.monotonic()
                if remaining<=0: raise subprocess.TimeoutExpired(argv,timeout)
                try:
                    code=proc.wait(timeout=min(1,remaining));break
                except subprocess.TimeoutExpired:
                    if time.monotonic()>=deadline:raise
        except BaseException:
            try: os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError: pass
            proc.wait(timeout=10)
            raise
        store.require_grant('research-run',root)
        out.seek(0);err.seek(0)
        stdout=out.read(MAX_OUTPUT).decode('utf-8','replace')
        artifact=None
        if code==0 and p['operation']=='train-offline':
            # Explicit bounded data-only export, not a writable host mount or pickle loader.
            lines=stdout.splitlines()
            exports=[x[len('ACP_ARTIFACT_BASE64:'):] for x in lines if x.startswith('ACP_ARTIFACT_BASE64:')]
            if len(exports)!=1: raise ValueError('Expected exactly one artifact line')
            data=base64.b64decode(exports[0],validate=True)
            if not 1<=len(data)<=512*1024: raise ValueError('Artifact size denied')
            digest=hashlib.sha256(data).hexdigest()
            dest=cfg.state_dir/'offline-artifacts'
            dest.mkdir(mode=0o700,exist_ok=True)
            if dest.is_symlink() or dest.stat().st_uid!=os.getuid() or dest.stat().st_mode&0o077:
                raise PermissionError('Private artifact directory required')
            final=dest/(digest+'.bin')
            with tempfile.NamedTemporaryFile(dir=dest,delete=False) as f:
                tmp=Path(f.name);f.write(data);f.flush();os.fsync(f.fileno())
            try:
                store.require_grant('research-run',root)
                try: os.link(tmp,final)
                except FileExistsError:
                    if final.is_symlink() or not final.is_file() or hashlib.sha256(final.read_bytes()).hexdigest()!=digest: raise
            finally: tmp.unlink(missing_ok=True)
            artifact={'id':final.name,'sha256':digest,'bytes':len(data)}
            stdout='\n'.join(x for x in lines if not x.startswith('ACP_ARTIFACT_BASE64:'))
        return {'profile':name,'operation':p['operation'],'exit_code':code,
                'stdout':stdout,
                'stderr':err.read(MAX_OUTPUT).decode('utf-8','replace'),
                'artifact':artifact,'output_mode':'bounded opaque artifact in private state; never deserialized by gateway'}
