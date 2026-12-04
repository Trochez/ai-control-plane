"""Operator-only qualification of fixed synthetic offline profiles. Never an MCP tool."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from .config import load
from .research_exec import command, trusted_rootfs, BWRAP

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--config')
    parser.add_argument('--root',required=True)
    parser.add_argument('--rootfs',required=True)
    args=parser.parse_args()
    if os.getuid()==0 or not sys.stdin.isatty():
        raise PermissionError('Run interactively as the non-root gateway user')
    cfg=load(args.config)
    root=cfg.roots[args.root]
    fs=Path(args.rootfs).resolve(strict=True)
    if fs==Path('/') or not trusted_rootfs(fs) or any(fs==r or fs.is_relative_to(r) or r.is_relative_to(fs) for r in cfg.roots.values()):
        raise PermissionError('Dedicated root-owned rootfs required')
    if not BWRAP.is_file() or BWRAP.is_symlink() or BWRAP.stat().st_uid!=0 or BWRAP.stat().st_mode&0o6022:
        raise PermissionError('Trusted bubblewrap missing')
    if input('Create synthetic fixture and register ONLY its two profiles? Type AUTHORIZE: ')!='AUTHORIZE':
        raise PermissionError('Not authorized')
    state=cfg.state_dir
    state.mkdir(mode=0o700,parents=True,exist_ok=True)
    src=Path(tempfile.mkdtemp(prefix='acp-qualification-',dir=root))
    marker=state/'qualification-host-marker'
    if marker.exists() or marker.is_symlink(): raise FileExistsError('Remove old qualification marker locally first')
    marker.write_text('synthetic host-only marker')
    test=src/'isolation.py'
    train=src/'training.py'
    net=os.readlink('/proc/self/ns/net')
    pid=os.readlink('/proc/self/ns/pid')
    test.write_text(
        'import os,pathlib,socket\n'
        'assert not pathlib.Path('+repr(str(marker))+').exists(), "host marker exposed"\n'
        'assert os.readlink("/proc/self/ns/net")!='+repr(net)+', "network namespace shared"\n'
        'assert os.readlink("/proc/self/ns/pid")!='+repr(pid)+', "PID namespace shared"\n'
        'assert "ACP_QUALIFICATION_SECRET" not in os.environ, "host env exposed"\n'
        'assert not pathlib.Path("/mnt/c/Windows").exists(), "Windows mount exposed"\n'
        'try:\n pathlib.Path("/input/denied").write_text("bad")\nexcept OSError: pass\nelse: raise AssertionError("input writable")\n'
        'pathlib.Path("/output/probe").write_text("ok")\n'
        's=socket.socket();s.settimeout(1)\n'
        'try:\n s.connect(("192.0.2.1",443))\nexcept OSError: pass\nelse: raise AssertionError("unexpected network access")\n'
        'finally: s.close()\n'
        'print("ISOLATION_FIXTURE_PASS")\n',encoding='utf-8')
    train.write_text(
        'import base64,json\n'
        'x=[1,2,3]; y=[2,4,6]\n'
        'weight=sum(a*b for a,b in zip(x,y))/sum(a*a for a in x)\n'
        'assert weight==2\n'
        'print("TRAIN_FIXTURE_PASS")\n'
        'print("ACP_ARTIFACT_BASE64:"+base64.b64encode(json.dumps({"weight":weight}).encode()).decode())\n',encoding='utf-8')
    env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','ACP_QUALIFICATION_SECRET':'synthetic-only'}
    try:
        result=subprocess.run(command(fs,src,test.name),env=env,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=30,check=False)
        if result.returncode or 'ISOLATION_FIXTURE_PASS' not in result.stdout:
            raise RuntimeError('Sandbox probe failed: '+result.stderr[-2000:])
    finally:
        marker.unlink(missing_ok=True)
    registry=state/'offline-profiles.json'
    if registry.is_symlink(): raise PermissionError('Registry symlink denied')
    profiles=json.loads(registry.read_text()) if registry.exists() else {}
    for name,entry,operation in [('acp-isolation-fixture',test,'python-test'),('acp-training-fixture',train,'train-offline')]:
        profiles[name]={'root':args.root,'operation':operation,'rootfs':str(fs),'input':str(src),'script':entry.name,
                        'sha256':hashlib.sha256(entry.read_bytes()).hexdigest(),'timeout':30,'qualified':True}
    with tempfile.NamedTemporaryFile(mode='w',dir=state,delete=False) as f:
        tmp=Path(f.name);json.dump(profiles,f);f.flush();os.fsync(f.fileno())
    try: os.replace(tmp,registry)
    finally: tmp.unlink(missing_ok=True)
    print(json.dumps({'qualification':'FIXTURE_PASS','root':args.root,'profiles':['acp-isolation-fixture','acp-training-fixture'],'input':str(src),'warning':'Synthetic test only; no production profile qualified'}))
if __name__=='__main__': main()
