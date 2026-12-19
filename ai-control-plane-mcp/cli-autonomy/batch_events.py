"""ACP 2.5 candidate: sealed dispatch batches and durable completion outbox.

No network, queue mutation, agent execution, or production migration. Callers
must supply a verified principal from the authentication boundary, never from
an MCP argument. Use a private ledger on the ACP host.
"""
from __future__ import annotations
import contextlib,datetime as dt,hashlib,json,math,sqlite3,time,uuid
from pathlib import Path

FINAL=frozenset(("SUCCEEDED","FAILED","CANCELLED"))
UNCERTAIN=frozenset(("INTERRUPTED","TIMED_OUT"))
MAX_MEMBERS=256
EVENT="batch.completed"
def iso(t):return dt.datetime.fromtimestamp(t,dt.timezone.utc).isoformat()
def canonical(v):return json.dumps(v,ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False)
def valid_id(v):
    if not isinstance(v,str) or not 1<=len(v)<=128 or any(ord(c)<33 or ord(c)>126 for c in v):raise ValueError("Invalid identifier")
    return v
@contextlib.contextmanager
def transaction(path):
    with contextlib.closing(sqlite3.connect(path,timeout=10,isolation_level=None)) as d:
        d.row_factory=sqlite3.Row
        d.execute("PRAGMA foreign_keys=ON")
        d.execute("BEGIN IMMEDIATE")
        try:yield d;d.commit()
        except BaseException:d.rollback();raise
@contextlib.contextmanager
def source(path):
    with contextlib.closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True,timeout=3)) as d:
        d.row_factory=sqlite3.Row;d.execute("PRAGMA query_only=ON");d.execute("BEGIN")
        try:yield d
        finally:d.rollback()

class Ledger:
    def __init__(self,path,queue):
        self.path=Path(path).resolve();self.queue=Path(queue).resolve()
        if self.path==self.queue or self.path.exists() and self.queue.exists() and self.path.samefile(self.queue):raise ValueError("Separate ledger required")
        if not self.queue.is_file():raise ValueError("Queue not found")
        with transaction(self.path) as d:
            for stmt in (
                "CREATE TABLE IF NOT EXISTS batches(id TEXT PRIMARY KEY,owner TEXT NOT NULL,idem TEXT NOT NULL,state TEXT NOT NULL,created REAL NOT NULL,sealed REAL,completed REAL,UNIQUE(owner,idem))",
                "CREATE TABLE IF NOT EXISTS members(batch TEXT NOT NULL REFERENCES batches(id),job TEXT NOT NULL UNIQUE,session TEXT NOT NULL,workspace TEXT NOT NULL,adapter TEXT NOT NULL,created REAL NOT NULL,PRIMARY KEY(batch,job))",
                "CREATE TABLE IF NOT EXISTS completion(batch TEXT PRIMARY KEY REFERENCES batches(id),event_id TEXT UNIQUE NOT NULL,body TEXT NOT NULL,results TEXT NOT NULL)",
                "CREATE TABLE IF NOT EXISTS routes(batch TEXT PRIMARY KEY REFERENCES batches(id),route TEXT UNIQUE NOT NULL,owner TEXT NOT NULL)",
                "CREATE TABLE IF NOT EXISTS outbox(event_id TEXT PRIMARY KEY REFERENCES completion(event_id),route TEXT NOT NULL,state TEXT NOT NULL,attempts INTEGER NOT NULL DEFAULT 0,next_at REAL NOT NULL DEFAULT 0,lease_until REAL NOT NULL DEFAULT 0,lease TEXT)"
            ):d.execute(stmt)
    @staticmethod
    def _batch(d,owner,batch):
        r=d.execute("SELECT * FROM batches WHERE id=? AND owner=?",(valid_id(batch),valid_id(owner))).fetchone()
        if r is None:raise ValueError("Unknown or unauthorized batch")
        return r
    def create(self,owner,idem):
        valid_id(owner);valid_id(idem)
        with transaction(self.path) as d:
            r=d.execute("SELECT id FROM batches WHERE owner=? AND idem=?",(owner,idem)).fetchone()
            if r:return r[0]
            b=str(uuid.uuid4());d.execute("INSERT INTO batches VALUES(?,?,?,'OPEN',?,NULL,NULL)",(b,owner,idem,time.time()));return b
    def bind_route(self,owner,batch,verified_route):
        """Internal call only after subscription verification; one origin per batch."""
        valid_id(verified_route)
        with transaction(self.path) as d:
            b=self._batch(d,owner,batch)
            old=d.execute("SELECT route FROM routes WHERE batch=?",(batch,)).fetchone()
            if old:
                if old[0]!=verified_route:raise ValueError("Batch already bound to another origin")
                return
            if b["state"]=="COMPLETE":raise ValueError("Do not bind after completion")
            d.execute("INSERT INTO routes VALUES(?,?,?)",(batch,verified_route,owner))
    def add(self,owner,batch,jobs,authorized_workspaces):
        """Explicit membership, trusted authorization + dispatch association required.

        HTTP integration must create/submit/bind jobs atomically or recover a
        durable dispatch intent. Do not expose this method as arbitrary job
        claiming to a remote caller; workspace access alone is insufficient.
        """
        if not isinstance(jobs,list) or not 1<=len(jobs)<=MAX_MEMBERS or len(set(jobs))!=len(jobs):raise ValueError("Invalid members")
        rows=[]
        with source(self.queue) as q:
            for j in jobs:
                r=q.execute("SELECT id,session,workspace,adapter,created FROM jobs WHERE id=?",(valid_id(j),)).fetchone()
                if not r or r["workspace"] not in authorized_workspaces or not isinstance(r["session"],str):raise ValueError("Unauthorized or missing job")
                rows.append(tuple(r))
        with transaction(self.path) as d:
            b=self._batch(d,owner,batch)
            existing={r[0] for r in d.execute("SELECT job FROM members WHERE batch=?",(batch,))}
            if set(jobs)<=existing:return
            if b["state"]!="OPEN":raise ValueError("Sealed membership is immutable")
            if len(existing|set(jobs))>MAX_MEMBERS:raise ValueError("Batch limit")
            for r in rows:
                if r[0] in existing:continue
                prior=d.execute("SELECT batch FROM members WHERE job=?",(r[0],)).fetchone()
                if prior:raise ValueError("Job already belongs to another batch")
                d.execute("INSERT INTO members VALUES(?,?,?,?,?,?)",(batch,*r))
    def seal(self,owner,batch):
        with transaction(self.path) as d:
            b=self._batch(d,owner,batch)
            if b["state"]!="OPEN":return
            if not d.execute("SELECT 1 FROM members WHERE batch=?",(batch,)).fetchone():raise ValueError("Empty batch")
            if not d.execute("SELECT 1 FROM routes WHERE batch=?",(batch,)).fetchone():raise ValueError("Verified origin route required")
            d.execute("UPDATE batches SET state='SEALED',sealed=? WHERE id=?",(time.time(),batch))
    def scan(self,batch):
        """No emission until all sealed members reach known terminal state.

        INTERRUPTED/TIMED_OUT are deliberately not accepted: current ACP
        cannot guarantee that detached descendants or uncertain effects ended.
        Only known CLI lifecycle completion, not arbitrary OS descendants,
        is qualified here. No heuristic global-idle notification.
        """
        with transaction(self.path) as d:
            b=d.execute("SELECT * FROM batches WHERE id=?",(valid_id(batch),)).fetchone()
            if not b:raise ValueError("Unknown batch")
            if b["state"]!="SEALED":return None
            members=d.execute("SELECT * FROM members WHERE batch=? ORDER BY job",(batch,)).fetchall()
            if not members:raise RuntimeError("Empty sealed batch")
            results=[]
            with source(self.queue) as q:
                for m in members:
                    r=q.execute("SELECT id,session,workspace,adapter,created,status,finished,code,answer,error FROM jobs WHERE id=?",(m["job"],)).fetchone()
                    if not r or any(r[k]!=m[k] for k in ("session","workspace","created")):return None
                    # Adapter may change on qualified pre-launch fallback.
                    if r["status"] not in FINAL or type(r["finished"]) not in (float,int) or not math.isfinite(r["finished"]) or r["finished"]<r["created"]:return None
                    if q.execute("SELECT 1 FROM adaptive_reservations WHERE job_id=? AND status='reserved'",(m["job"],)).fetchone():return None
                    if r["status"]=="SUCCEEDED" and r["code"]!=0:return None
                    results.append(dict(r))
            event_id="evt_"+hashlib.sha256(("acp-batch-v1:"+batch).encode()).hexdigest()
            ts=max(r["finished"] for r in results)
            summary={"batch_id":batch,"total":len(results),"succeeded":sum(r["status"]=="SUCCEEDED" for r in results),
                     "jobs":[{k:r[k] for k in ("id","workspace","adapter","status","code")} for r in results]}
            body=canonical({"eventId":event_id,"name":EVENT,"timestamp":iso(ts),"data":summary,"cursor":None})
            if len(body.encode())>262144:raise ValueError("Event body too large")
            route=d.execute("SELECT route FROM routes WHERE batch=?",(batch,)).fetchone()[0]
            d.execute("INSERT INTO completion VALUES(?,?,?,?)",(batch,event_id,body,canonical(results)))
            d.execute("INSERT INTO outbox(event_id,route,state) VALUES(?,?,'PENDING')",(event_id,route))
            d.execute("UPDATE batches SET state='COMPLETE',completed=? WHERE id=?",(ts,batch))
            return event_id
    def results(self,owner,batch,authorized_workspaces):
        """Full final outputs: authorized pull, never webhook text."""
        with transaction(self.path) as d:
            b=self._batch(d,owner,batch)
            if b["state"]!="COMPLETE":raise ValueError("Batch incomplete")
            r=json.loads(d.execute("SELECT results FROM completion WHERE batch=?",(batch,)).fetchone()[0])
            if any(x["workspace"] not in authorized_workspaces for x in r):raise ValueError("Access revoked")
            return r
    def claim(self,now=None):
        now=time.time() if now is None else now
        with transaction(self.path) as d:
            r=d.execute("""SELECT o.*,c.body,c.batch FROM outbox o JOIN completion c ON c.event_id=o.event_id
                WHERE (o.state='PENDING' AND o.next_at<=?) OR (o.state='SENDING' AND o.lease_until<=?)
                ORDER BY o.next_at,o.event_id LIMIT 1""",(now,now)).fetchone()
            if not r:return None
            if r["attempts"]>=8:
                d.execute("UPDATE outbox SET state='DEAD',lease=NULL WHERE event_id=?",(r["event_id"],));return None
            token=str(uuid.uuid4())
            d.execute("UPDATE outbox SET state='SENDING',attempts=attempts+1,lease_until=?,lease=? WHERE event_id=?",(now+60,token,r["event_id"]))
            return dict(r,lease=token,attempts=r["attempts"]+1)
    def finish(self,event_id,lease,status,now=None):
        """2xx is receipt only. Stable event ID on retries, never exactly-once network."""
        now=time.time() if now is None else now
        with transaction(self.path) as d:
            r=d.execute("SELECT attempts FROM outbox WHERE event_id=? AND lease=? AND state='SENDING'",(event_id,lease)).fetchone()
            if not r:return False
            if isinstance(status,int) and 200<=status<300:state="ACKED"
            elif status in (408,425,429) or status is None or isinstance(status,int) and 500<=status<600:
                state="PENDING" if r[0]<8 else "DEAD"
            else:state="DEAD"
            d.execute("UPDATE outbox SET state=?,next_at=?,lease=NULL,lease_until=0 WHERE event_id=?",(state,now+min(3600,5*2**r[0]),event_id))
            return True
