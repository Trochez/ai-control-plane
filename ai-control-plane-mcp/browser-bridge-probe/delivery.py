"""Durable, explicitly routed extension delivery. No automatic retry after send fence."""
import contextlib,hashlib,json,sqlite3,time,uuid
from pathlib import Path
ROUTE="EXTENSION_ONLY"
@contextlib.contextmanager
def tx(path):
    with contextlib.closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=rw",uri=True,timeout=2)) as d:
        d.row_factory=sqlite3.Row
        d.execute("PRAGMA foreign_keys=ON")
        d.execute("BEGIN IMMEDIATE")
        try:
            d.execute("""CREATE TABLE IF NOT EXISTS extension_delivery(
              batch TEXT PRIMARY KEY REFERENCES batches(id), event_id TEXT UNIQUE NOT NULL,
              digest TEXT NOT NULL, token TEXT NOT NULL, state TEXT NOT NULL,
              lease_until REAL NOT NULL, updated REAL NOT NULL)""")
            yield d
            d.commit()
        except BaseException:
            d.rollback();raise
def eligible(d,urls,batch=None):
    rows=d.execute("""SELECT b.id,o.url,c.event_id,c.results FROM batches b
      JOIN normal_origin o ON o.batch=b.id JOIN completion c ON c.batch=b.id
      WHERE b.owner='local-acp' AND b.state='COMPLETE' AND o.ack IS NULL
      AND o.browser_state='EXTENSION_ONLY' AND o.ready_at IS NOT NULL
      AND EXISTS(SELECT 1 FROM members m WHERE m.batch=b.id)
      AND NOT EXISTS(SELECT 1 FROM members m WHERE m.batch=b.id AND m.workspace!='test')
      ORDER BY o.ready_at,b.id""")
    return [r for r in rows if r["url"] in urls and (batch is None or r["id"]==batch)]
def claim(path,urls,now=None):
    now=time.time() if now is None else now
    with tx(path) as d:
        for r in eligible(d,urls):
            old=d.execute("SELECT * FROM extension_delivery WHERE batch=?",(r["id"],)).fetchone()
            if old and (old["state"]!="PREPARING" or old["lease_until"]>now):continue
            token=str(uuid.uuid4());digest=hashlib.sha256(r["results"].encode()).hexdigest()
            d.execute("""INSERT INTO extension_delivery VALUES(?,?,?,?, 'PREPARING',?,?)
              ON CONFLICT(batch) DO UPDATE SET token=excluded.token,lease_until=excluded.lease_until,updated=excluded.updated""",
              (r["id"],r["event_id"],digest,token,now+60,now))
            return {"batch_id":r["id"],"url":r["url"],"event_id":r["event_id"],"result_digest":digest,"token":token}
    return None
def fence(path,urls,batch,token,now=None):
    now=time.time() if now is None else now
    with tx(path) as d:
        rows=eligible(d,urls,batch)
        r=d.execute("SELECT * FROM extension_delivery WHERE batch=? AND token=?",(batch,token)).fetchone()
        if not rows or not r or r["state"]!="PREPARING" or r["lease_until"]<=now:return False
        c=rows[0]
        if r["event_id"]!=c["event_id"] or r["digest"]!=hashlib.sha256(c["results"].encode()).hexdigest():return False
        d.execute("UPDATE extension_delivery SET state='SEND_FENCED',updated=? WHERE batch=?",(now,batch))
        return True
def finish(path,batch,token,state):
    if state not in ("SEND_ATTEMPTED","SEND_UNCERTAIN","BLOCKED_AFTER_FENCE"):raise ValueError("Invalid state")
    with tx(path) as d:
        return d.execute("UPDATE extension_delivery SET state=?,updated=? WHERE batch=? AND token=? AND state='SEND_FENCED'",(state,time.time(),batch,token)).rowcount==1
