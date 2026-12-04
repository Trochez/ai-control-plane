import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from acp_mcp.config import load
from acp_mcp.policy import Denied
from acp_mcp.server import Protocol, serve_http
from acp_mcp.tools import Gateway, TOOLS

class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        self.root=self.base/'files';self.root.mkdir()
        self.state=self.base/'state'
        self.config=self.base/'config.toml'
        self.config.write_text(f'''[server]
state_dir = "{self.state}"
port = 19991
allow_unauthenticated_loopback = true
[roots]
workspace = "{self.root}"
[policy]
max_read_bytes = 10000
''')
        self.cfg=load(self.config)
        self.gateway=Gateway(self.cfg)
        self.p=Protocol(self.gateway)

    def rpc(self,method,params=None):
        return self.p.handle({'jsonrpc':'2.0','id':7,'method':method,'params':params or {}})

    def tool(self,name,args=None):
        return self.rpc('tools/call',{'name':name,'arguments':args or {}})['result']

    def test_initialize_and_discovery(self):
        r=self.rpc('initialize',{'protocolVersion':'2025-11-25'})
        self.assertEqual(r['result']['protocolVersion'],'2025-11-25')
        self.assertEqual(len(self.rpc('tools/list')['result']['tools']),len(TOOLS))
        self.assertFalse(self.tool('list_roots')['isError'])
        self.assertEqual(self.rpc('server/discover')['error']['code'],-32601)

    def test_read_and_search(self):
        (self.root/'hello.txt').write_text('abc\nWorld here\n')
        self.assertIn('World',self.tool('read_file',{'root':'workspace','path':'hello.txt'})['structuredContent']['content'])
        hits=self.tool('search_text',{'root':'workspace','query':'world'})['structuredContent']['matches']
        self.assertEqual(len(hits),1)

    def test_denies_traversal_and_symlink_escape(self):
        (self.base/'outside.txt').write_text('private')
        (self.root/'escape').symlink_to(self.base/'outside.txt')
        for name in ['../outside.txt','escape','/etc/passwd']:
            self.assertTrue(self.tool('read_file',{'root':'workspace','path':name})['isError'],name)

    def test_denies_secrets_via_symlinks_within_root(self):
        (self.root/'.env').write_text('API_KEY=top_secret')
        (self.root/'alias').symlink_to(self.root/'.env')
        for name in ['.env','alias']:
            self.assertTrue(self.tool('read_file',{'root':'workspace','path':name})['isError'])
        names=[x['name'] for x in self.tool('list_files',{'root':'workspace'})['structuredContent']['entries']]
        self.assertNotIn('.env',names);self.assertNotIn('alias',names)

    def test_write_requires_local_grant_and_optimistic_lock(self):
        args={'root':'workspace','path':'new.txt','content':'hello','expected_sha256':''}
        self.assertTrue(self.tool('write_file',args)['isError'])
        self.gateway.store.grant('write','workspace',300)
        self.assertFalse(self.tool('write_file',args)['isError'])
        self.assertTrue(self.tool('write_file',args)['isError'])
        old=hashlib.sha256(b'hello').hexdigest()
        self.assertFalse(self.tool('write_file',{**args,'expected_sha256':old,'content':'updated'})['isError'])
        self.assertEqual((self.root/'new.txt').read_text(),'updated')

    def test_new_file_does_not_require_chmod_on_drvfs(self):
        """DrvFs may reject chmod although mkstemp and rename succeed."""
        args={'root':'workspace','path':'new_drvfs.txt','content':'hello','expected_sha256':''}
        self.gateway.store.grant('write','workspace',300)
        with patch('acp_mcp.tools.os.chmod',side_effect=PermissionError(1,'Operation not permitted')) as chmod:
            response=self.tool('write_file',args)
        self.assertFalse(response['isError'],response)
        self.assertEqual((self.root/'new_drvfs.txt').read_text(),'hello')
        chmod.assert_not_called()

    def test_replacing_existing_file_preserves_mode_or_fails_closed(self):
        target=self.root/'existing_drvfs.txt'
        target.write_text('original')
        self.gateway.store.grant('write','workspace',300)
        arguments={'root':'workspace','path':'existing_drvfs.txt',
                   'content':'changed','expected_sha256':hashlib.sha256(b'original').hexdigest()}
        with patch('acp_mcp.tools.os.chmod',side_effect=PermissionError(1,'Operation not permitted')):
            response=self.tool('write_file',arguments)
        self.assertTrue(response['isError'])
        self.assertEqual(target.read_text(),'original')
        self.assertEqual(list(self.root.glob('.acp-write-*')),[])

    def test_unknown_and_unallowed_params(self):
        self.assertTrue(self.tool('read_file',{'root':'workspace','path':'a','ignore_policy':True})['isError'])
        self.assertEqual(self.rpc('unrecognized')['error']['code'],-32601)

    def test_request_must_be_approved_exactly_once(self):
        arguments={'root':'workspace','cwd':'.','argv':['echo','okay']}
        request=self.tool('request_action',{'action':'run_command','arguments':arguments})['structuredContent']
        reqid=request['request_id']
        cmd={'request_id':reqid,'action':'run_command','arguments':arguments}
        self.assertTrue(self.tool('execute_action',cmd)['isError'])
        self.gateway.store.approve(reqid) # Simulates the external trusted CLI; never exposed as MCP tool.
        self.assertTrue(self.tool('execute_action',{**cmd,'arguments':{**arguments,'argv':['echo','different']}})['isError'])
        result=self.tool('execute_action',cmd)
        self.assertFalse(result['isError']);self.assertIn('okay',result['structuredContent']['stdout'])
        self.assertTrue(self.tool('execute_action',cmd)['isError'])

    def test_local_command_trust_exact_and_one_use(self):
        args={'root':'workspace','cwd':'.','argv':['echo','fixture']}
        with patch('acp_mcp.tools.os.getuid',return_value=1001):
            before=self.gateway.request_action('run_command',args)
            self.assertEqual(before['state'],'PENDING')
            self.gateway.store.trust_commands({'workspace':str(self.root)},3600)
            r=self.gateway.request_action('run_command',args)
            self.assertEqual(r['state'],'APPROVED')
            self.assertEqual(r['authorization'],'persistent_local_command_trust')
            self.assertNotIn('approve_locally',r)
            self.assertFalse(r['isolated'])
            with self.assertRaises(PermissionError):
                self.gateway.execute_action(r['request_id'],'run_command',{**args,'argv':['echo','changed']})
            self.assertIn('fixture',self.gateway.execute_action(r['request_id'],'run_command',args)['stdout'])
            with self.assertRaises(PermissionError):
                self.gateway.execute_action(r['request_id'],'run_command',args)
            with self.assertRaises(PermissionError):
                self.gateway.execute_action(before['request_id'],'run_command',args)
            target=self.root/'fixture.txt';target.write_text('fixture')
            delete=self.gateway.request_action('delete_file',{'root':'workspace','path':'fixture.txt','sha256':hashlib.sha256(b'fixture').hexdigest()})
            self.assertEqual(delete['state'],'PENDING')
            self.assertTrue(target.exists())
            self.assertTrue(self.gateway.server_info()['command_trust']['workspace']['active'])

    def test_command_trust_revocation_and_root_binding(self):
        args={'root':'workspace','cwd':'.','argv':['echo','fixture']}
        with patch('acp_mcp.tools.os.getuid',return_value=1001):
            self.gateway.store.trust_commands({'workspace':str(self.root)},3600)
            r=self.gateway.request_action('run_command',args)
            self.gateway.store.revoke_command_trust()
            with self.assertRaises(PermissionError):
                self.gateway.execute_action(r['request_id'],'run_command',args)
            self.assertEqual(self.gateway.request_action('run_command',args)['state'],'PENDING')
            self.gateway.store.trust_commands({'workspace':str(self.base/'different')},3600)
            self.assertEqual(self.gateway.request_action('run_command',args)['state'],'PENDING')
            self.gateway.store.trust_commands({'workspace':str(self.root)},3600)
            r=self.gateway.request_action('run_command',args)
            with self.gateway.store.connection() as db:
                db.execute('UPDATE command_trust SET expires_at=0')
            with self.assertRaises(PermissionError):
                self.gateway.execute_action(r['request_id'],'run_command',args)
        with patch('acp_mcp.tools.os.getuid',return_value=0):
            self.gateway.store.trust_commands({'workspace':str(self.root)},3600)
            self.assertEqual(self.gateway.request_action('run_command',args)['state'],'PENDING')

    def test_command_trust_requires_interactive_local_terminal(self):
        completed=subprocess.run([sys.executable,'-m','acp_mcp','--config',str(self.config),
                    'admin','trust-commands','--root','workspace','--minutes','60'],
                    cwd=Path(__file__).resolve().parents[1],input='TRUST_ARBITRARY_COMMANDS\n',
                    text=True,capture_output=True,timeout=7)
        self.assertEqual(completed.returncode,2)
        self.assertEqual(self.gateway.store.command_trust_status({'workspace':str(self.root)}),{})

    def test_delete_exact_sha_requires_approval(self):
        f=self.root/'delete.txt';f.write_text('remove')
        args={'root':'workspace','path':'delete.txt','sha256':hashlib.sha256(b'remove').hexdigest()}
        request=self.tool('request_action',{'action':'delete_file','arguments':args})['structuredContent']
        self.gateway.store.approve(request['request_id'])
        self.assertFalse(self.tool('execute_action',{'request_id':request['request_id'],'action':'delete_file','arguments':args})['isError'])
        self.assertFalse(f.exists())

    def test_stdio_real_subprocess(self):
        request_lines=[
            {'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-11-25'}},
            {'jsonrpc':'2.0','method':'notifications/initialized','params':{}},
            {'jsonrpc':'2.0','id':2,'method':'tools/list','params':{}},
            {'jsonrpc':'2.0','id':3,'method':'tools/call','params':{'name':'list_roots','arguments':{}}},
        ]
        command=[sys.executable,'-m','acp_mcp','--config',str(self.config),'serve','stdio']
        proc=subprocess.run(command, cwd=Path(__file__).resolve().parents[1],
                    input='\n'.join(json.dumps(x) for x in request_lines)+'\n',
                    text=True,capture_output=True,timeout=7)
        self.assertEqual(proc.returncode,0,proc.stderr)
        replies=[json.loads(line) for line in proc.stdout.strip().splitlines()]
        self.assertEqual([x['id'] for x in replies],[1,2,3])
        self.assertEqual(replies[2]['result']['structuredContent']['roots'][0]['alias'],'workspace')

    def test_cli_admin_rejects_piped_approval(self):
        args={'root':'workspace','cwd':'.','argv':['echo','hello']}
        req=self.gateway.store.request('run_command',args)
        completed=subprocess.run([sys.executable,'-m','acp_mcp','--config',str(self.config),
                            'admin','approve',req['request_id']],
                            cwd=Path(__file__).resolve().parents[1],input='AUTHORIZE\n',
                            text=True,capture_output=True,timeout=7)
        self.assertEqual(completed.returncode,2)
        self.assertIn('INTERACTIVE terminal',completed.stderr)
        self.assertEqual(self.gateway.store.get_request(req['request_id'])['state'],'PENDING')

    def test_workspace_agent_optional_bidirectional_trigger(self):
        with self.config.open('a') as f:
            f.write('\n[workspace_agents.reviewer]\ntrigger_id = "agtch_example_123"\n')
        with patch.dict(os.environ, {'WORKSPACE_AGENT_ACCESS_TOKEN':'TOKEN_FOR_TEST_ONLY'}):
            gw=Gateway(load(self.config))
            action={'agent':'reviewer','input':'Verify P000004','conversation_key':'run-P000004',
                    'idempotency_key':'p000004-review-v1'}
            req=gw.request_action('workspace_agent_trigger',action)
            gw.store.approve(req['request_id'])
            with patch.object(gw,'_workspace_agent_request',return_value={'http_status':202,'result':{
                    'conversation_url':'https://chatgpt.com/c/test','agent_trigger_run_id':'apirun_123'}}) as mock:
                result=gw.execute_action(req['request_id'],'workspace_agent_trigger',action)
                self.assertEqual(result['http_status'],202)
                mock.assert_called_once()
                self.assertEqual(mock.call_args.kwargs['idempotency_key'],'p000004-review-v1')

    def test_wsl_research_monitor(self):
        (self.root/'job.log').write_text('x'*200+' API_KEY=private-value')
        args={'root':'workspace','path':'job.log','max_bytes':64}
        result=self.tool('research_wsl_log_tail',args)
        self.assertFalse(result['isError'],result)
        self.assertTrue(result['structuredContent']['truncated'])
        self.assertNotIn('private-value',result['structuredContent']['tail'])
        (self.root/'alias.log').symlink_to(self.root/'job.log')
        self.assertTrue(self.tool('research_wsl_log_tail',{**args,'path':'alias.log'})['isError'])
        (self.root/'ckpt'/'slots').mkdir(parents=True)
        (self.root/'ckpt'/'slots'/'one.json').write_text('{}')
        (self.root/'ckpt'/'manifest.json').write_text('{}')
        r=self.tool('research_wsl_checkpoint',{'root':'workspace','path':'ckpt'})
        self.assertFalse(r['isError'],r)
        self.assertEqual(r['structuredContent']['slots'],1)
        self.assertTrue(r['structuredContent']['manifest_exists'])
        r=self.tool('research_wsl_resources',{'root':'workspace'})
        self.assertFalse(r['isError'],r)
        self.assertGreater(r['structuredContent']['disk']['total'],0)

    def test_redaction(self):
        from acp_mcp.tools import redact
        txt='Authorization: Bearer secretabc\nAPI_KEY=veryprivate\nsk-12345678901234567890'
        cleaned=redact(txt)
        self.assertNotIn('secretabc',cleaned)
        self.assertNotIn('veryprivate',cleaned)
        self.assertNotIn('sk-1234567890',cleaned)

    def test_prevents_public_binding(self):
        self.config.write_text(self.config.read_text().replace('port = 19991','port = 19991\nhost = "0.0.0.0"'))
        with self.assertRaises(ValueError):load(self.config)

    def test_http_auth_and_protocol(self):
        server_thread=threading.Thread(target=serve_http,args=(self.p,),daemon=True)
        server_thread.start()
        for _ in range(40):
            try:
                with urllib.request.urlopen('http://127.0.0.1:19991/health',timeout=.2) as r:
                    self.assertEqual(r.status,200);break
            except urllib.error.URLError:time.sleep(.03)
        payload=json.dumps({'jsonrpc':'2.0','id':1,'method':'tools/list'}).encode()
        request=urllib.request.Request('http://127.0.0.1:19991/mcp',payload,{'Content-Type':'application/json'})
        with urllib.request.urlopen(request,timeout=2) as response:
            data=json.load(response)
            self.assertIn('tools',data['result'])
        bad=urllib.request.Request('http://127.0.0.1:19991/mcp',payload,
                          {'Content-Type':'application/json','Origin':'http://evil.test'})
        with self.assertRaises(urllib.error.HTTPError) as result:urllib.request.urlopen(bad,timeout=2)
        self.assertEqual(result.exception.code,403)

if __name__=='__main__':unittest.main()
