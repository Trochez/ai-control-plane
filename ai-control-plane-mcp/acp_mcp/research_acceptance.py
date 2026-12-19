"""Local, repeatable acceptance for synthetic research fixtures (not a trading workload)."""
import argparse
import hashlib
import http.client
import json
import re
import ssl
import time
from .config import load
from .tools import Gateway
from .server import Protocol
from .research_download import HOST,validate

ARCHIVE='/data/spot/daily/klines/BTCUSDT/1m/BTCUSDT-1m-2024-01-01.zip'

def checksum():
    c=http.client.HTTPSConnection(HOST,443,timeout=15,context=ssl.create_default_context())
    try:
        c.request('GET',ARCHIVE+'.CHECKSUM',headers={'Accept-Encoding':'identity'})
        r=c.getresponse()
        if r.status!=200: raise RuntimeError('Published checksum unavailable')
        raw=r.read(4097)
        if len(raw)>4096: raise RuntimeError('Checksum response too large')
        fields=raw.decode('ascii').split()
        if len(fields)!=2 or fields[1].lstrip('*')!=ARCHIVE.rsplit('/',1)[1]:
            raise RuntimeError('Unexpected published checksum format')
        validate(ARCHIVE,fields[0])
        return fields[0]
    finally: c.close()

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--config')
    p.add_argument('--root',required=True)
    p.add_argument('--live-download',action='store_true')
    a=p.parse_args()
    cfg=load(a.config)
    gw=Gateway(cfg)
    rpc=Protocol(gw)
    def approvals():
        with gw.store.connection() as db:
            return db.execute('SELECT COUNT(*) FROM approvals').fetchone()[0]
    before=approvals()
    start=time.time()
    def tool(name,args):
        result=rpc.handle({'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':name,'arguments':args}})['result']
        if result.get('isError'): raise RuntimeError(name+': '+str(result.get('content')))
        return result['structuredContent']
    names={x['name'] for x in rpc.handle({'jsonrpc':'2.0','id':2,'method':'tools/list','params':{}})['result']['tools']}
    assert {'research_wsl_offline_run','research_wsl_download','research_wsl_resources','research_wsl_log_tail','research_wsl_checkpoint'}<=names
    artifact=None
    for _ in range(10):
        r=tool('research_wsl_offline_run',{'root':a.root,'profile':'acp-isolation-fixture'})
        assert r['exit_code']==0 and 'ISOLATION_FIXTURE_PASS' in r['stdout'],r
        r=tool('research_wsl_offline_run',{'root':a.root,'profile':'acp-training-fixture'})
        assert r['exit_code']==0 and 'TRAIN_FIXTURE_PASS' in r['stdout'],r
        artifact=r['artifact']
        assert re.fullmatch(r'[0-9a-f]{64}\.bin',artifact['id'])
        file=cfg.state_dir/'offline-artifacts'/artifact['id']
        assert file.is_file() and not file.is_symlink() and hashlib.sha256(file.read_bytes()).hexdigest()==artifact['sha256']
    download=None
    if a.live_download:
        sha=checksum()
        file=cfg.state_dir/'historical-artifacts'/(sha+'.zip')
        if file.exists():
            assert file.is_file() and not file.is_symlink() and hashlib.file_digest(file.open('rb'),'sha256').hexdigest()==sha
            download={'sha256':sha,'status':'VERIFIED_EXISTING_NOT_NEW_DOWNLOAD'}
        else:
            download=tool('research_wsl_download',{'root':a.root,'path':ARCHIVE,'sha256':sha})
            assert download['sha256']==sha
    result={'fixture_rounds_passed':10,'offline_rpc_calls':20,'gateway_tools':len(names),
            'new_legacy_requests':approvals()-before,'artifact':artifact,
            'download':download,'elapsed_seconds':round(time.time()-start,2),
            'scope':'synthetic local acceptance; not remote MCP or long-running production training'}
    assert result['new_legacy_requests']==0,result
    print(json.dumps(result,ensure_ascii=False))
    print('LOCAL_FIXTURE_ACCEPTANCE=PASS')
if __name__=='__main__':main()
