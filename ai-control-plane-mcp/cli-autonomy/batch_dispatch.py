"""Private graph dispatch intent; only jobs created by this service join the batch."""
import hashlib,json
from batch_events import canonical,transaction,MAX_MEMBERS,valid_id
import adaptive_dag,worktree_scheduler,uuid
import timing_probe
import project_pilot
import project_evidence_v4
import project_evidence_v5
import project_evidence_v6
import project_evidence_v7

class Dispatch:
    def __init__(self,ledger,queue,workspaces):
        self.l=ledger;self.q=queue;self.workspaces=frozenset(workspaces)
        if not self.workspaces or not self.workspaces<=set(queue.c["workspaces"]):raise ValueError("Explicit local workspace allowlist required")
        # No accidental association with a different ACP queue.
        if queue.path.resolve()!=ledger.queue:raise ValueError("Queue identity mismatch")
        with transaction(ledger.path) as d:
            d.execute("CREATE TABLE IF NOT EXISTS dispatch_intent(batch TEXT PRIMARY KEY REFERENCES batches(id),digest TEXT NOT NULL,request TEXT NOT NULL,graph_id TEXT)")
    def submit(self,owner,batch,nodes,adapter=None):
        # Restrict actual dispatch to the locally configured allowlist.
        normalized=adaptive_dag.validate(nodes,self.workspaces)
        # External prerequisites may disclose/attach unrelated work; not supported in v1.
        if any(n["depends_on_jobs"] for n in normalized):raise ValueError("External dependencies unsupported in batch v1")
        request=canonical({"nodes":normalized,"adapter":adapter})
        digest=hashlib.sha256(request.encode()).hexdigest()
        binding=None
        with transaction(self.l.path) as d:
            b=self.l._batch(d,owner,batch)
            if self.l.path.resolve()==(self.q.path.parent/"normal-batches.sqlite3").resolve():
                project_pilot.authorize(d,self.q.c,batch,normalized,adapter)
            if adapter==timing_probe.ADAPTER:timing_probe.authorize(d,self.q,batch,normalized)
            if not d.execute("SELECT 1 FROM routes WHERE batch=?",(batch,)).fetchone():raise ValueError("Origin subscription required before dispatch")
            old=d.execute("SELECT * FROM dispatch_intent WHERE batch=?",(batch,)).fetchone()
            if old and old["digest"]!=digest:raise ValueError("Batch dispatch immutable")
            if old and old["graph_id"] and b["state"] in ("SEALED","COMPLETE"):
                return {"batch_id":batch,"graph_id":old["graph_id"],"reused":True}
            if self.l.path.resolve()==(self.q.path.parent/"normal-batches.sqlite3").resolve():binding=worktree_scheduler.bound_batch(d,self.q,batch,normalized,adapter)
            else:worktree_scheduler.reject_legacy(self.q,normalized)
            if not old:
                if b["state"]!="OPEN":raise ValueError("Batch not open")
                d.execute("INSERT INTO dispatch_intent VALUES(?,?,?,NULL)",(batch,digest,request))
        # Queue's own atomic graph idempotency recovers a crash in the two-store
        # gap. Do not use an arbitrary job identifier supplied by the client.
        engine=project_pilot.engine(self.q.c.get("normal_project_pilot"))
        if self.l.path.resolve()==(self.q.path.parent/"normal-batches.sqlite3").resolve() and engine in (project_evidence_v4,project_evidence_v5,project_evidence_v6,project_evidence_v7) and {n["workspace"] for n in normalized}=={"ai_control_plane"}:
            with self.q.db() as db:engine.worker_ready(self.q,db)
        g=worktree_scheduler.submit_bound(self.q,normalized,batch,adapter,binding,lambda:str(uuid.uuid4())) if binding else timing_probe.submit_graph(self.q,batch,normalized) if adapter==timing_probe.ADAPTER else self.q.submit_graph(normalized,"batch:"+batch,adapter)
        ids=[x["job_id"] for x in g["nodes"]]
        if len(ids)!=len(normalized):raise RuntimeError("Graph membership mismatch")
        self.l.add(owner,batch,ids,self.workspaces)
        self.l.seal(owner,batch)
        with transaction(self.l.path) as d:
            d.execute("UPDATE dispatch_intent SET graph_id=? WHERE batch=?",(g["graph_id"],batch))
        return {"batch_id":batch,"graph_id":g["graph_id"],"total":len(ids)}
    def recover(self,owner,batch):
        with transaction(self.l.path) as d:
            self.l._batch(d,owner,batch)
            r=d.execute("SELECT request FROM dispatch_intent WHERE batch=?",(batch,)).fetchone()
            if not r:return None
            req=json.loads(r[0])
        return self.submit(owner,batch,req["nodes"],req["adapter"])
