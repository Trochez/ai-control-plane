"""Patch a STAGED copy of 1.1.0-rc2; never changes an installation directly."""
import argparse
import shutil
from pathlib import Path

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Unexpected source: missing or ambiguous patch anchor: " + old)
    return s.replace(old, new, 1)

def patch(stage, candidate):
    package = stage / "acp_mcp"
    paths = {name: package / name for name in ("tools.py", "cli.py", "server.py")}
    if any(not p.is_file() or p.is_symlink() for p in paths.values()):
        raise ValueError("Invalid stage")
    if (package / "ssh_read.py").exists():
        raise ValueError("SSH module already present; refuse double patch")
    s = paths["tools.py"].read_text(encoding="utf-8")
    if "'version':'1.1.0-rc2'" not in s:
        raise ValueError("Expected active rc2 source; no downgrade or unknown upgrade")
    s = once(s, "from .store import Store", "from .store import Store\nfrom .ssh_read import ReadProfiles")
    s = once(s, "('list_ssh_hosts',", "('ssh_read_profiles','List fixed SSH read profiles and local grant status',{'host':STR},['host'],True,False),\n('ssh_read_query','Execute a fixed read-only SSH profile with a live local grant; no arbitrary commands',{'host':STR,'profile':STR},['host','profile'],True,False),\n('list_ssh_hosts',")
    s = once(s, "'openWorldHint':name in (", "'openWorldHint':name in ('ssh_read_query',")
    s = once(s, "self.store = Store(config.state_dir)", "self.store = Store(config.state_dir)\n        self.ssh_read = ReadProfiles(self)")
    s = once(s, "    def list_ssh_hosts(self):", "    def ssh_read_profiles(self, host: str):\n        return self.ssh_read.status(host)\n\n    def ssh_read_query(self, host: str, profile: str):\n        return self.ssh_read.query(host, profile)\n\n    def list_ssh_hosts(self):")
    s = once(s, "'version':'1.1.0-rc2'", "'version':'1.1.0-rc3'")
    c = paths["cli.py"].read_text(encoding="utf-8")
    c = once(c, "    args=p.parse_args()", "    sg=ad.add_parser('ssh-read-grant');sg.add_argument('--host',required=True);sg.add_argument('--profile',action='append',required=True);sg.add_argument('--minutes',type=int,default=10080)\n    ss=ad.add_parser('ssh-read-status');ss.add_argument('--host',required=True)\n    sr=ad.add_parser('ssh-read-revoke');sr.add_argument('--host',required=True)\n    args=p.parse_args()")
    c = once(c, "            elif args.admin_action=='revoke-grants':", "            elif args.admin_action=='ssh-read-status':\n                print(json.dumps(gateway.ssh_read.status(args.host),indent=2))\n            elif args.admin_action=='ssh-read-grant':\n                from .ssh_read import MAX_MINUTES\n                catalog=gateway.ssh_read.catalog(args.host)\n                if not 1<=args.minutes<=MAX_MINUTES or any(x not in catalog for x in args.profile):\n                    raise ValueError('Invalid profile or duration')\n                print(json.dumps({'host':args.host,'minutes':args.minutes,'commands':{x:catalog[x][-1] for x in args.profile}},indent=2))\n                _tty_confirm('Type AUTHORIZE to permit repeated fixed read-only SSH queries until expiry: ')\n                print(json.dumps(gateway.ssh_read.activate(args.host,args.profile,args.minutes),indent=2))\n            elif args.admin_action=='ssh-read-revoke':\n                print('REVOKED:',gateway.ssh_read.revoke(args.host))\n            elif args.admin_action=='revoke-grants':")
    v = paths["server.py"].read_text(encoding="utf-8")
    v = once(v, "'Commands, SSH, delete, Docker mutation and plan execution require an exact '", "'Fixed SSH read profiles require an active local grant; arbitrary commands, SSH, delete, Docker mutation and plan execution require an exact '")
    # The existing rc2 server advertises a stale initialize version on some installs.
    import re
    v, n = re.subn(r"('serverInfo':\{'name':'ai-control-plane-mcp','version':)'(?:1\.0\.0|1\.1\.0-rc2)'", r"\1'1.1.0-rc3'", v)
    if n != 1:
        raise ValueError("Unexpected MCP initialize version")
    new = candidate / "acp_mcp" / "ssh_read.py"
    test = candidate / "tests" / "test_ssh_read.py"
    if not new.is_file() or not test.is_file():
        raise ValueError("Missing reviewed candidate files")
    for text in (s,c,v,new.read_text(encoding="utf-8")):
        compile(text, "<staged>", "exec")
    for name, value in (("tools.py",s),("cli.py",c),("server.py",v)):
        paths[name].write_text(value, encoding="utf-8")
    shutil.copyfile(new, package / "ssh_read.py")
    (stage / "tests").mkdir(exist_ok=True)
    shutil.copyfile(test, stage / "tests" / "test_ssh_read.py")
    print("STAGED_RC3=PASS")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    args = parser.parse_args()
    patch(args.stage.resolve(), args.candidate.resolve())
