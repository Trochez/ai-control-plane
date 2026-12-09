"""Private graph dispatch intent; only jobs created by this service join the batch."""
import hashlib,json
from batch_events import canonical,transaction,MAX_MEMBERS,valid_id
import adaptive_dag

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
        with transaction(self.l.path) as d:
            b=self.l._batch(d,owner,batch)
            if not d.execute("SELECT 1 FROM routes WHERE batch=?",(batch,)).fetchone():raise ValueError("Origin subscription required before dispatch")
            old=d.execute("SELECT * FROM dispatch_intent WHERE batch=?",(batch,)).fetchone()
            if old and old["digest"]!=digest:raise ValueError("Batch dispatch immutable")
            if not old:
                if b["state"]!="OPEN":raise ValueError("Batch not open")
                d.execute("INSERT INTO dispatch_intent VALUES(?,?,?,NULL)",(batch,digest,request))
            elif old["graph_id"] and b["state"] in ("SEALED","COMPLETE"):
                return {"batch_id":batch,"graph_id":old["graph_id"],"reused":True}
        # Queue's own atomic graph idempotency recovers a crash in the two-store
        # gap. Do not use an arbitrary job identifier supplied by the client.
        g=self.q.submit_graph(normalized,"batch:"+batch,adapter)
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
