import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, MagicMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from acp_mcp.research_download import validate,download,HOST
from acp_mcp.research_exec import profile,command,run

class TestResearchExecution(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        root=self.base/'root'; root.mkdir()
        state=self.base/'state'; state.mkdir(mode=0o700)
        fs=self.base/'rootfs'; fs.mkdir()
        source=root/'curated';source.mkdir()
        (source/'test.py').write_text('print(42)')
        self.cfg=SimpleNamespace(roots={'research':root},state_dir=state)
        self.store=MagicMock()
        self.p={'root':'research','operation':'python-test','rootfs':str(fs),'input':str(source),
                'script':'test.py','sha256':hashlib.sha256(b'print(42)').hexdigest(),'timeout':5,'qualified':False}
        self.registry=state/'offline-profiles.json'
        self.save()
        trust=patch('acp_mcp.research_exec.trusted_rootfs',return_value=True)
        trust.start();self.addCleanup(trust.stop)
    def save(self):
        self.registry.write_text(json.dumps({'test':self.p}))
        self.registry.chmod(0o600)
    def test_profile_fixed_and_hash(self):
        _,fs,source,script,timeout=profile(self.cfg,'research','test')
        argv=command(fs,source,script)
        self.assertIn('--unshare-all',argv)
        self.assertIn('--clearenv',argv)
        self.assertIn('--cap-drop',argv)
        self.assertNotIn('--bind',argv)
        self.assertEqual(argv[-1],'/input/test.py')
        (source/'test.py').write_text('print(43)')
        with self.assertRaises(PermissionError): profile(self.cfg,'research','test')
    def test_unauthorized_root_and_broad_mount(self):
        with self.assertRaises(PermissionError): profile(self.cfg,'other','test')
        self.p['input']=str(self.cfg.roots['research']);self.save()
        with self.assertRaises(PermissionError):profile(self.cfg,'research','test')
    def test_download_validation(self):
        digest='a'*64
        good='/data/spot/daily/klines/BTCUSDT/1m/BTCUSDT-1m-2024-01-01.zip'
        validate(good,digest)
        for bad in ('https://evil.invalid/a.zip','/api/v3/order','/data/spot/daily/klines/../x.zip','/data/spot/daily/klines/x.zip?key=1'):
            with self.assertRaises(ValueError):validate(bad,digest)
        with self.assertRaises(ValueError):validate(good,'wrong')
    def test_download_no_grant(self):
        self.store.require_grant.side_effect=PermissionError('denied')
        with patch('acp_mcp.research_download.http.client.HTTPSConnection') as net:
            with self.assertRaises(PermissionError):download(self.cfg,self.store,'research','/data/spot/daily/klines/x.zip','a'*64)
            net.assert_not_called()
    def test_download_mock_checksum_and_no_overwrite(self):
        body=b'fixture-not-a-real-archive'
        sha=hashlib.sha256(body).hexdigest()
        path='/data/spot/daily/klines/x.zip'
        with patch('acp_mcp.research_download.http.client.HTTPSConnection') as net:
            resp=net.return_value.getresponse.return_value
            resp.status=200
            resp.getheader.return_value=str(len(body))
            resp.read.side_effect=[body,b'']
            out=download(self.cfg,self.store,'research',path,sha)
            self.assertEqual(out['bytes'],len(body))
            self.assertEqual(net.call_args.args[:2],(HOST,443))
            self.assertEqual(net.return_value.request.call_args.args[:2],('GET',path))
            with self.assertRaises(FileExistsError):download(self.cfg,self.store,'research',path,sha)
    def test_redirect_and_checksum_denied(self):
        path='/data/spot/daily/klines/x.zip'
        with patch('acp_mcp.research_download.http.client.HTTPSConnection') as net:
            resp=net.return_value.getresponse.return_value
            resp.status=302
            with self.assertRaises(ValueError):download(self.cfg,self.store,'research',path,'a'*64)
            resp.status=200;resp.getheader.return_value='3';resp.read.side_effect=[b'bad',b'']
            with self.assertRaises(ValueError):download(self.cfg,self.store,'research',path,'a'*64)
            self.assertEqual(list((self.cfg.state_dir/'historical-artifacts').iterdir()),[])
if __name__=='__main__':unittest.main()
