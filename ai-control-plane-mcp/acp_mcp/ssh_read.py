"""Fixed read-only SSH profiles. Activation is local-only."""
import hashlib
import re
import secrets
import shlex
import time
from .config import expand
from .store import stable_json

HOST = "p3r_server"
MAX_MINUTES = 43200
FIXED = {
    "uptime": ("/usr/bin/uptime",),
    "memory": ("/usr/bin/free", "-m"),
    "disk_root": ("/usr/bin/df", "-Pk", "/"),
    "clock": ("/usr/bin/date", "-u", "+%Y-%m-%dT%H:%M:%SZ"),
}

class ReadProfiles:
    def __init__(self, gateway):
        self.gateway = gateway
        self.store = gateway.store
        with self.store.connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS ssh_read_grants (
                host TEXT NOT NULL, profile TEXT NOT NULL, fingerprint TEXT NOT NULL,
                grant_id TEXT NOT NULL, expires_at REAL NOT NULL,
                PRIMARY KEY(host, profile))""")

    def catalog(self, host):
        if host != HOST:
            raise PermissionError("SSH read profiles restricted to p3r_server")
        entry = self.gateway.policy.safe_ssh_host(host)
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]{0,252}", entry["hostname"]):
            raise ValueError("Invalid SSH hostname")
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]{0,63}", entry["user"]):
            raise ValueError("Invalid SSH user")
        port = entry.get("port", 22)
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("Invalid SSH port")
        commands = dict(FIXED)
        unit = entry.get("read_only_unit")
        if unit is not None:
            if not isinstance(unit, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.@-]{0,127}\.service", unit):
                raise ValueError("Invalid locally configured read_only_unit")
            commands["collector_status"] = (
                "/usr/bin/systemctl", "--no-pager", "show",
                "--property=ActiveState,SubState,MainPID,NRestarts,ExecMainStatus",
                "--", unit)
        ssh = ["/usr/bin/ssh", "-F", "/dev/null", "-T",
               "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
               "-o", "UpdateHostKeys=no", "-o", "ForwardAgent=no",
               "-o", "ForwardX11=no", "-o", "ClearAllForwardings=yes",
               "-o", "PermitLocalCommand=no", "-o", "ProxyCommand=none",
               "-o", "ProxyJump=none", "-o", "ControlMaster=no",
               "-o", "ControlPath=none", "-o", "ConnectTimeout=10",
               "-p", str(port)]
        if entry.get("known_hosts"):
            ssh += ["-o", "UserKnownHostsFile=" + str(expand(entry["known_hosts"]))]
        if entry.get("identity_file"):
            ssh += ["-i", str(expand(entry["identity_file"])), "-o", "IdentitiesOnly=yes"]
        ssh += ["--", entry["user"] + "@" + entry["hostname"]]
        return {name: ssh + [shlex.join(cmd)] for name, cmd in commands.items()}

    @staticmethod
    def fingerprint(host, profile, argv):
        return hashlib.sha256(stable_json([host, profile, argv]).encode()).hexdigest()

    @staticmethod
    def audit(db, action, outcome, detail):
        db.execute("INSERT INTO audit(at,action,outcome,detail) VALUES(?,?,?,?)",
                   (time.time(), action, outcome, stable_json(detail)))

    def activate(self, host, profiles, minutes):
        catalog = self.catalog(host)
        if type(minutes) is not int or not 1 <= minutes <= MAX_MINUTES:
            raise ValueError("Duration must be 1..43200 minutes")
        if not profiles or any(p not in catalog for p in profiles):
            raise ValueError("Select explicitly configured profile names")
        result = []
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            expiry = time.time() + minutes * 60
            for profile in sorted(set(profiles)):
                gid = "sshro_" + secrets.token_hex(12)
                fp = self.fingerprint(host, profile, catalog[profile])
                db.execute("INSERT OR REPLACE INTO ssh_read_grants VALUES(?,?,?,?,?)",
                           (host, profile, fp, gid, expiry))
                detail = dict(host=host, profile=profile, grant_id=gid, expires_at=expiry)
                self.audit(db, "ssh_read_activate", "OK", detail)
                result.append(detail)
            db.commit()
        return result

    def revoke(self, host):
        if host != HOST:
            raise PermissionError("Unknown SSH read host")
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            count = db.execute("DELETE FROM ssh_read_grants WHERE host=?", (host,)).rowcount
            self.audit(db, "ssh_read_revoke", "OK", dict(host=host, count=count))
            db.commit()
        return count

    def active(self, row, host, profile, argv):
        return bool(row and row["expires_at"] > time.time() and
                    row["fingerprint"] == self.fingerprint(host, profile, argv))

    def status(self, host):
        catalog = self.catalog(host)
        with self.store.connection() as db:
            rows = {r["profile"]: r for r in db.execute(
                "SELECT * FROM ssh_read_grants WHERE host=?", (host,))}
        return dict(host=host, profiles=[
            dict(profile=p, active=self.active(rows.get(p), host, p, argv),
                 expires_at=rows[p]["expires_at"] if p in rows else None)
            for p, argv in sorted(catalog.items())])

    def query(self, host, profile):
        try:
            catalog = self.catalog(host)
            if profile not in catalog:
                raise PermissionError("Unknown fixed SSH read profile")
            argv = catalog[profile]
        except (ValueError, PermissionError):
            self.store.audit("ssh_read_query", "DENIED", {"reason": "invalid_host_or_profile"})
            raise
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM ssh_read_grants WHERE host=? AND profile=?",
                             (host, profile)).fetchone()
            allowed = self.active(row, host, profile, argv)
            detail = dict(host=host, profile=profile)
            if allowed:
                detail["grant_id"] = row["grant_id"]
            self.audit(db, "ssh_read_query", "ADMITTED" if allowed else "DENIED", detail)
            db.commit()
        if not allowed:
            raise PermissionError("Active local SSH read grant required; no legacy approval fallback")
        try:
            result = self.gateway._subprocess(argv, timeout=min(15, self.gateway.cfg.command_timeout))
            self.store.audit("ssh_read_result", "OK" if result["exit_code"] == 0 else "NONZERO",
                             {**detail, "exit_code": result["exit_code"]})
            return {**result, "host": host, "profile": profile, "grant_id": detail["grant_id"]}
        except Exception as exc:
            self.store.audit("ssh_read_result", "ERROR", {**detail, "error_type": type(exc).__name__})
            raise
