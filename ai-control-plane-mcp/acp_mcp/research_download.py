"""Bounded, checksum-verified public historical archives; no credentials or redirects."""
import hashlib
import http.client
import os
import re
import ssl
import tempfile
import time
from pathlib import Path

HOST='data.binance.vision'
MAX_BYTES=128*1024*1024

def validate(path,digest):
    if not isinstance(path,str) or len(path)>1024 or not re.fullmatch(r'/data/(?:spot|futures/(?:um|cm))/(?:daily|monthly)/(?:aggTrades|trades|klines)/[A-Za-z0-9_./-]+\.zip',path):
        raise ValueError('Only public historical Binance ZIP paths are allowed')
    if any(x in ('','.','..') for x in path[1:].split('/')):
        raise ValueError('Invalid archive path')
    if not isinstance(digest,str) or not re.fullmatch(r'[0-9a-f]{64}',digest):
        raise ValueError('Expected published SHA256 required')

def download(cfg,store,root,path,sha256):
    validate(path,sha256)
    if root not in cfg.roots: raise PermissionError('Unknown root')
    store.require_grant('research-download',root)
    # Only a fixed private artifact directory, never arbitrary host file writes.
    dest=cfg.state_dir/'historical-artifacts'
    dest.mkdir(mode=0o700,exist_ok=True)
    if dest.is_symlink() or dest.stat().st_uid!=os.getuid() or dest.stat().st_mode&0o077:
        raise PermissionError('Private artifact directory required')
    final=dest/(sha256+'.zip')
    if final.exists(): raise FileExistsError('Artifact already exists; no overwrite')
    conn=http.client.HTTPSConnection(HOST,443,timeout=15,context=ssl.create_default_context())
    tmp=None
    try:
        conn.request('GET',path,headers={'User-Agent':'ACP-research/2.2','Accept-Encoding':'identity'})
        resp=conn.getresponse()
        if resp.status!=200: raise ValueError('Archive request failed; redirects not followed')
        size=resp.getheader('Content-Length')
        if size is None or not size.isdecimal() or not 1<=int(size)<=MAX_BYTES:
            raise ValueError('Missing or excessive archive size')
        deadline=time.monotonic()+120
        h=hashlib.sha256(); n=0
        with tempfile.NamedTemporaryFile(dir=dest,delete=False) as out:
            tmp=Path(out.name)
            while True:
                store.require_grant('research-download',root)
                if time.monotonic()>deadline: raise TimeoutError('Download deadline')
                b=resp.read(65536)
                if not b: break
                n+=len(b)
                if n>MAX_BYTES or n>int(size): raise ValueError('Archive too large')
                h.update(b);out.write(b)
            out.flush();os.fsync(out.fileno())
        if n!=int(size) or h.hexdigest()!=sha256: raise ValueError('Archive checksum or length mismatch')
        store.require_grant('research-download',root)
        os.link(tmp,final) # Atomic create; never overwrite.
        return {'artifact':final.name,'bytes':n,'sha256':sha256,'storage':'private gateway state; local export only'}
    finally:
        conn.close()
        if tmp is not None: tmp.unlink(missing_ok=True)
