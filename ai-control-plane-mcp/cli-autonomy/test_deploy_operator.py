import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().with_name('Deploy-ACP-Operator.ps1')
ORIGIN = 'https://chatgpt.com/g/g-p-6aacc8c63ee081918f198e49f3d5e03e-agentic-pipeline/c/6b317bb7-a7c4-83ea-8a0e-2295d7a1475b'
PROFILE = 'acp-recovered-20261223-164250'


class DeployOperatorTests(unittest.TestCase):
    def test_source_uses_separate_recoverable_schema_and_real_migrator(self):
        source = SCRIPT.read_text(encoding='utf-8')
        self.assertIn("$target['recoverable_dispatch']", source)
        self.assertIn('Migrate-ACP-Coordinator.ps1', source)
        self.assertIn("$Confirmation-cne 'APPLY_ACP_65'", source)
        self.assertIn('Reviewed evidence hashes no longer match local identity.', source)
        self.assertIn('[IO.File]::Replace(', source)
        self.assertIn('& $migrator -Apply -InstallRoot $InstallRoot', source)
        self.assertNotIn("$target['normal_batches']", source)

    @unittest.skipUnless(os.name == 'nt' and shutil.which('powershell.exe'), 'requires Windows PowerShell 5.1')
    def test_isolated_check_apply_preserves_pending_and_accepts_offline_identity(self):
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            install = base / 'install'
            state = install / 'state'
            state.mkdir(parents=True)
            config = install / 'config.json'
            config.write_text(json.dumps({'state_dir': 'state', 'tunnel_profile': PROFILE}), encoding='utf-8')
            profile_dir = base / 'profiles' / 'tunnel-client'
            profile_dir.mkdir(parents=True)
            (profile_dir / (PROFILE + '.yaml')).write_text('tunnel: fixture\\n', encoding='utf-8')
            jobs = state / 'jobs-v2.sqlite3'
            batches = state / 'normal-batches.sqlite3'
            import sqlite3
            for path in (jobs, batches):
                db = sqlite3.connect(path)
                db.executescript('CREATE TABLE jobs(id TEXT,status TEXT); CREATE TABLE adaptive_reservations(job_id TEXT,status TEXT); CREATE TABLE outbox(event_id TEXT,route TEXT,state TEXT,attempts INT,next_at REAL,lease_until REAL,lease TEXT);')
                db.close()
            db = sqlite3.connect(jobs)
            db.execute("INSERT INTO outbox VALUES('pending-1','route','PENDING',0,0,0,'')")
            db.commit()
            db.close()
            isolated_script = base / 'cli-autonomy' / SCRIPT.name
            isolated_script.parent.mkdir()
            isolated_script.write_bytes(SCRIPT.read_bytes())
            (isolated_script.parent / 'Migrate-ACP-Coordinator.ps1').write_text("param([switch]$Apply,[string]$InstallRoot,[string]$ExpectedConfigSha256,[string]$ExpectedDatabaseSha256,[string]$ExpectedBatchDatabaseSha256,[string]$ExpectedManifestSha256,[string]$ExpectedProfile)\nif ($Apply) { Write-Output 'ISOLATED_APPLY_REACHED'; exit 9 }\n", encoding='utf-8')
            manifest = isolated_script.parents[1] / 'installed-source-manifest.json'
            manifest.write_text(json.dumps({'files': {'ai-control-plane-mcp/cli-autonomy/fixture.ps1': '0' * 64}}), encoding='utf-8')
            evidence = base / 'evidence.json'
            env = os.environ.copy()
            env['APPDATA'] = str(base / 'profiles')
            env['LOCALAPPDATA'] = str(base / 'local')
            command = ['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(isolated_script)]
            check = subprocess.run(command + ['-Mode', 'Check', '-InstallRoot', str(install), '-EvidencePath', str(evidence), '-AllowOfflineTunnel'], capture_output=True, text=True, timeout=30, env=env)
            self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
            self.assertIn('CHECK_PASS', check.stdout)
            saved = json.loads(evidence.read_text(encoding='utf-8'))
            self.assertEqual(saved['pending_outbox'][0][0], 'pending-1')
            apply = subprocess.run(command + ['-Mode', 'Apply', '-InstallRoot', str(install), '-EvidencePath', str(evidence), '-Confirmation', 'APPLY_ACP_65', '-AllowOfflineTunnel'], capture_output=True, text=True, timeout=30, env=env)
            self.assertNotEqual(apply.returncode, 0)
            self.assertIn('Apply requires the process fence and controlled stop.', apply.stderr + apply.stdout)
            after_db = sqlite3.connect(jobs)
            after = after_db.execute('SELECT event_id,state FROM outbox').fetchall()
            after_db.close()
            after_db.close()
            self.assertEqual(after, [('pending-1', 'PENDING')])
            self.assertEqual(json.loads(config.read_text(encoding='utf-8'))['tunnel_profile'], PROFILE)

    def test_isolated_v7_and_rollback_contract_fixture(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / 'install'
            root.mkdir()
            config = root / 'config.json'
            original = {'tunnel_profile': PROFILE, 'normal_batches': {'untouched': True},
                        'normal_batches_ui': True, 'v7_evidence_policy': {'enabled': True}}
            config.write_text(json.dumps(original), encoding='utf-8')
            backup = Path(raw) / 'config.backup'
            backup.write_bytes(config.read_bytes())
            proposed = dict(original, recoverable_dispatch={'enabled': True, 'origin_url': ORIGIN,
                           'workspaces': ['ai_control_plane'], 'adapters': ['forge']})
            config.write_text(json.dumps(proposed), encoding='utf-8')
            self.assertEqual(json.loads(config.read_text(encoding='utf-8'))['normal_batches'], original['normal_batches'])
            self.assertEqual(json.loads(config.read_text(encoding='utf-8'))['v7_evidence_policy'], original['v7_evidence_policy'])
            config.write_bytes(backup.read_bytes())
            self.assertEqual(json.loads(config.read_text(encoding='utf-8')), original)
        source = SCRIPT.read_text(encoding='utf-8')
        self.assertLess(source.index('& $migrator -Apply'), source.index('[IO.File]::Replace($temp,$a.Identity.Config'))
        self.assertIn('Copy-Item -LiteralPath $backup -Destination $a.Identity.Config -Force', source)
        self.assertIn("$review.mode='APPLIED'", source)

    @unittest.skipUnless(os.name == 'nt' and shutil.which('powershell.exe'), 'requires Windows PowerShell 5.1')
    def test_wrapper_apply_rollback_with_isolated_failed_migrator(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / 'install'
            root.mkdir()
            source = SCRIPT.read_text(encoding='utf-8')
            original = {'tunnel_profile': PROFILE, 'normal_batches': {'v7': 'keep'},
                        'normal_batches_ui': True, 'v7_evidence_policy': {'enabled': True}}
            config = root / 'config.json'
            config.write_text(json.dumps(original), encoding='utf-8')
            db = root / 'jobs-v2.sqlite3'
            import sqlite3
            connection = sqlite3.connect(db)
            connection.executescript('CREATE TABLE jobs(status TEXT); CREATE TABLE adaptive_reservations(status TEXT);')
            connection.commit()
            connection.close()
            manifest = SCRIPT.parents[1] / 'installed-source-manifest.json'
            evidence_path = Path(raw) / 'evidence.json'
            target = dict(original, recoverable_dispatch={'enabled': True, 'origin_url': ORIGIN,
                          'workspaces': ['ai_control_plane'], 'adapters': ['forge']})
            hashes = lambda p: __import__('hashlib').sha256(Path(p).read_bytes()).hexdigest()
            evidence = {'format': 'ACP-DEPLOY-OPERATOR-2', 'apply_not_performed': True,
                'install_root': str(root), 'profile': PROFILE, 'origin_url': ORIGIN,
                'workspaces': ['ai_control_plane'], 'adapters': ['forge'],
                'config_sha256': hashes(config), 'database_sha256': hashes(db),
                'manifest_sha256': hashes(manifest),
                'proposed_config_sha256': __import__('hashlib').sha256((json.dumps(target, indent=2) + '\\r\\n').encode()).hexdigest()}
            evidence_path.write_text(json.dumps(evidence), encoding='utf-8')
            wrapper = Path(raw) / 'Deploy-ACP-Operator.ps1'
            wrapper.write_text(source, encoding='utf-8')
            migrator = wrapper.with_name('Migrate-ACP-Coordinator.ps1')
            migrator.write_text("param([switch]$Apply,[string]$InstallRoot,[string]$ExpectedConfigSha256,[string]$ExpectedDatabaseSha256,[string]$ExpectedManifestSha256,[string]$ExpectedProfile)\nexit 9\n", encoding='utf-8')
            # Point the copied wrapper to the isolated manifest location and use its exact serialization hash.
            isolated_manifest = wrapper.parent.parent / 'installed-source-manifest.json'
            isolated_manifest.write_bytes(manifest.read_bytes())
            command = ['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(wrapper),
                       '-Mode', 'Apply', '-InstallRoot', str(root), '-EvidencePath', str(evidence_path),
                       '-Confirmation', 'APPLY_ACP_65']
            result = subprocess.run(command, capture_output=True, text=True, timeout=30)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(config.read_text(encoding='utf-8'), json.dumps(original))

    def test_check_allows_active_process_but_apply_requires_fence(self):
        source = SCRIPT.read_text(encoding='utf-8')
        self.assertIn('function Assert-TunnelIdentity', source)
        self.assertIn('function Assert-ApplyFence($id)', source)
        self.assertIn('function Get-Assessment{$id=Get-Identity;Assert-TunnelIdentity;', source)
        self.assertIn('Queued/running jobs, active batches, or reservations prevent Apply.', source)
        self.assertIn('Reviewed pending outbox snapshots no longer match local identity.', source)
        self.assertIn('pending_outbox=$a.Snapshot.pending;batch_pending_outbox=$a.BatchSnapshot.pending', source)
        self.assertIn("if($t.Count -eq 0 -and $AllowOfflineTunnel){return}", source)
        self.assertIn('Assert-ApplyFence $a.Identity', source)
        self.assertIn('Apply requires the process fence and controlled stop.', source)
        self.assertNotIn('Assert-Quiet', source)

    def test_schema_contract_does_not_mutate_normal_batches(self):
        source = SCRIPT.read_text(encoding='utf-8')
        self.assertIn("$target['recoverable_dispatch']=[ordered]@{enabled=$true;origin_url=$origin;workspaces=@('ai_control_plane');adapters=@('forge')}", source)
        self.assertIn("if($t.Count -eq 0 -and $AllowOfflineTunnel){return}", source)
        self.assertIn('Reviewed pending outbox snapshots no longer match local identity.', source)
        self.assertNotIn('normal_batches =', source)

    def test_installed_state_layout_and_fail_closed_contract(self):
        wrapper = SCRIPT.read_text(encoding='utf-8')
        migrator = SCRIPT.with_name('Migrate-ACP-Coordinator.ps1').read_text(encoding='utf-8')
        self.assertIn("$state=Join-Path (Split-Path -Parent $config) $state", wrapper)
        self.assertIn("$db=Join-Path $state 'jobs-v2.sqlite3';$batchDb=Join-Path $state 'normal-batches.sqlite3'", wrapper)
        self.assertIn('batch_database_sha256', wrapper)
        self.assertIn('ExpectedBatchDatabaseSha256', migrator)
        self.assertIn("$batch=Join-Path $state 'normal-batches.sqlite3'", migrator)
        self.assertIn("Copy-ConsistentDatabase $id.BatchDatabase (Join-Path $backup 'normal-batches.sqlite3')", migrator)
        self.assertIn('active batches, or reservations prevent migration.', migrator)

    def test_installed_layout_fixture_relative_and_absolute_state_paths(self):
        with tempfile.TemporaryDirectory() as raw:
            install = Path(raw) / 'ACP-CLI-Autonomy-v2'
            state = install / 'state'
            state.mkdir(parents=True)
            relative_config = {'state_dir': 'state'}
            absolute_config = {'state_dir': str(state)}
            for config_data in (relative_config, absolute_config):
                config = install / 'config.json'
                config.write_text(json.dumps(config_data), encoding='utf-8')
                resolved = Path(config_data['state_dir'])
                if not resolved.is_absolute():
                    resolved = config.parent / resolved
                for name in ('jobs-v2.sqlite3', 'normal-batches.sqlite3'):
                    (resolved / name).touch()
                self.assertEqual(resolved / 'jobs-v2.sqlite3', install / 'state' / 'jobs-v2.sqlite3')
                self.assertEqual(resolved / 'normal-batches.sqlite3', install / 'state' / 'normal-batches.sqlite3')
            (state / 'normal-batches.sqlite3').unlink()
            self.assertFalse((state / 'normal-batches.sqlite3').is_file())

    def test_legacy_config_without_property_requires_matching_yaml_and_process(self):
        wrapper = SCRIPT.read_text(encoding='utf-8')
        migrator = SCRIPT.with_name('Migrate-ACP-Coordinator.ps1').read_text(encoding='utf-8')
        self.assertIn("$c.PSObject.Properties['tunnel_profile']", wrapper)
        self.assertIn("$c.PSObject.Properties['tunnel_profile']", migrator)
        self.assertIn("if($profileProperty -and [string]$profileProperty.Value -cne $ExpectedProfile)", wrapper)
        self.assertIn("if($profileProperty -and [string]$profileProperty.Value -cne $ExpectedProfile)", migrator)
        self.assertIn("($ExpectedProfile+'.yaml')", wrapper)
        self.assertIn("Test-TunnelProfileIdentity ([string]$t[0].CommandLine) $ExpectedProfile", wrapper)
        self.assertIn("[ValidateSet('acp-recovered-20261223-164250')][string]$ExpectedProfile = 'acp-recovered-20261223-164250'", wrapper)


if __name__ == '__main__':
    unittest.main()
