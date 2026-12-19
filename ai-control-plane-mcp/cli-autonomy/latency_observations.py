"""Bounded, private-ticket polling diagnostics. No delivery or authorization authority.
Only numeric/enumerated data; no content, secrets, URLs or client wall-clock assertions.
Server records arrival before status; prior RPC timing is a client observation.
"""
import sqlite3,contextlib
LIMIT=128
MAX_MS=86400000
FIELDS={"seq","cause","visibility","gap_ms","late_ms","previous_rtt_ms","previous_server_ms","failures"}
CAUSES={"initial","timer","visible","focus","pageshow"}
VISIBILITY={"visible","hidden","unknown"}
def valid(x):
    if not isinstance(x,dict) or set(x)!=FIELDS:return False
    if x["cause"] not in CAUSES or x["visibility"] not in VISIBILITY:return False
    for k in ("seq","gap_ms","late_ms","previous_rtt_ms","previous_server_ms","failures"):
        if type(x[k]) is not int or not 0<=x[k]<=MAX_MS:return False
    return x["seq"]>=1 and x["failures"]<=1000
def migrate(d):
    d.execute("""CREATE TABLE IF NOT EXISTS normal_poll_observation(
      id INTEGER PRIMARY KEY AUTOINCREMENT,batch TEXT NOT NULL REFERENCES batches(id),
      digest TEXT NOT NULL,arrival REAL NOT NULL,transport TEXT NOT NULL,
      seq INTEGER NOT NULL,cause TEXT NOT NULL,visibility TEXT NOT NULL,
      gap_ms INTEGER NOT NULL,late_ms INTEGER NOT NULL,previous_rtt_ms INTEGER NOT NULL,
      previous_server_ms INTEGER NOT NULL,failures INTEGER NOT NULL,complete_before_status INTEGER NOT NULL)""")
    d.execute("CREATE INDEX IF NOT EXISTS normal_poll_observation_batch ON normal_poll_observation(batch,digest,id)")
    d.execute("""CREATE TABLE IF NOT EXISTS normal_poll_summary(
      batch TEXT NOT NULL,digest TEXT NOT NULL,total INTEGER NOT NULL,first_at REAL NOT NULL,last_at REAL NOT NULL,
      max_arrival_gap_s REAL NOT NULL,max_reported_late_ms INTEGER NOT NULL,max_reported_rtt_ms INTEGER NOT NULL,
      max_reported_server_ms INTEGER NOT NULL,first_complete_at REAL,
      PRIMARY KEY(batch,digest))""")
    # Additive schema; V1 readers and writes remain compatible.
    columns={r[1] for r in d.execute("PRAGMA table_info(normal_poll_observation)")}
    for k,kind in (("response_at","REAL"),("response_state","TEXT"),("response_ms","INTEGER"),("claim_arrival","REAL"),("client_rtt_ms","INTEGER")):
        if k not in columns:d.execute("ALTER TABLE normal_poll_observation ADD COLUMN "+k+" "+kind)
def observe(d,batch,digest,arrival,transport,x):
    # Call only after normal lease, ticket, scope and revocation checks.
    # A telemetry failure never blocks an otherwise valid poll.
    try:
        if not valid(x):return False
    except (TypeError,ValueError):return False
    try:
        d.execute("SAVEPOINT latency_sample")
        complete=int(bool(d.execute("SELECT 1 FROM completion WHERE batch=?",(batch,)).fetchone()))
        cursor=d.execute("""INSERT INTO normal_poll_observation(batch,digest,arrival,transport,seq,cause,visibility,gap_ms,late_ms,previous_rtt_ms,previous_server_ms,failures,complete_before_status)
          VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",(batch,digest,arrival,transport,x["seq"],x["cause"],x["visibility"],x["gap_ms"],x["late_ms"],x["previous_rtt_ms"],x["previous_server_ms"],x["failures"],complete))
        d.execute("""INSERT INTO normal_poll_summary VALUES(?,?,1,?,?,0,?,?,?,?)
          ON CONFLICT(batch,digest) DO UPDATE SET total=total+1,
          max_arrival_gap_s=MAX(max_arrival_gap_s,excluded.last_at-last_at),
          last_at=MAX(last_at,excluded.last_at),max_reported_late_ms=MAX(max_reported_late_ms,excluded.max_reported_late_ms),
          max_reported_rtt_ms=MAX(max_reported_rtt_ms,excluded.max_reported_rtt_ms),max_reported_server_ms=MAX(max_reported_server_ms,excluded.max_reported_server_ms),
          first_complete_at=COALESCE(first_complete_at,excluded.first_complete_at)""",
          (batch,digest,arrival,arrival,x["late_ms"],x["previous_rtt_ms"],x["previous_server_ms"],arrival if complete else None))
        d.execute("""DELETE FROM normal_poll_observation WHERE batch=? AND digest=? AND id NOT IN
          (SELECT id FROM normal_poll_observation WHERE batch=? AND digest=? ORDER BY id DESC LIMIT ?)""",(batch,digest,batch,digest,LIMIT))
        sample_id=cursor.lastrowid
        d.execute("RELEASE latency_sample")
        return sample_id
    except sqlite3.Error:
        try:d.execute("ROLLBACK TO latency_sample");d.execute("RELEASE latency_sample")
        except sqlite3.Error:pass
        return False
@contextlib.contextmanager
def diagnostic_write(path):
    # Never wait for the normal ten-second ledger write timeout just to
    # persist optional diagnostics.
    with contextlib.closing(sqlite3.connect(path,timeout=.15,isolation_level=None)) as d:
        d.row_factory=sqlite3.Row
        d.execute("PRAGMA foreign_keys=ON")
        d.execute("BEGIN IMMEDIATE")
        try:yield d;d.commit()
        except BaseException:d.rollback();raise
def response(d,batch,digest,sample_id,state,elapsed,observed):
    if not sample_id:return False
    if state not in ("COMPLETE","PENDING","STATUS_ERROR"):raise ValueError("Invalid response observation")
    return d.execute("""UPDATE normal_poll_observation SET response_at=?,response_state=?,response_ms=?
      WHERE id=? AND batch=? AND digest=? AND response_at IS NULL""",
      (observed,state,min(MAX_MS,max(0,elapsed)),sample_id,batch,digest)).rowcount==1
def claim_received(d,batch,digest,transport,x,observed):
    # Only a correlated claim RPC proves that the client submitted a receipt.
    # A client report is not authenticated host evidence or a delivery grant.
    if not isinstance(x,dict) or set(x)!={"sample_id","rtt_ms"}:return False
    if type(x["sample_id"]) is not int or not 1<=x["sample_id"]<=9223372036854775807 or type(x["rtt_ms"]) is not int or not 0<=x["rtt_ms"]<=MAX_MS:return False
    return d.execute("""UPDATE normal_poll_observation SET claim_arrival=?,client_rtt_ms=?
      WHERE id=? AND batch=? AND digest=? AND transport=? AND response_state='COMPLETE'
      AND response_at<=? AND claim_arrival IS NULL""",
      (observed,x["rtt_ms"],x["sample_id"],batch,digest,transport,observed)).rowcount==1
def read(d,batch,digest):
    if not d.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='normal_poll_summary'").fetchone():return None
    row=d.execute("SELECT total,first_at,last_at,max_arrival_gap_s,max_reported_late_ms,max_reported_rtt_ms,max_reported_server_ms,first_complete_at FROM normal_poll_summary WHERE batch=? AND digest=?",(batch,digest)).fetchone()
    if not row:return None
    recent=[dict(r) for r in d.execute("""SELECT arrival,transport,seq,cause,visibility,gap_ms,late_ms,previous_rtt_ms,previous_server_ms,failures,complete_before_status
      FROM normal_poll_observation WHERE batch=? AND digest=? ORDER BY id DESC LIMIT 32""",(batch,digest))]
    cols={r[1] for r in d.execute("PRAGMA table_info(normal_poll_observation)")}
    stages=[]
    if "response_at" in cols:
        stages=[dict(r) for r in d.execute("""SELECT id AS sample_id,seq,arrival,transport,response_at,response_state,response_ms,claim_arrival,client_rtt_ms
          FROM normal_poll_observation WHERE batch=? AND digest=? ORDER BY id DESC LIMIT 32""",(batch,digest))]
    return {"summary":dict(row),"recent":list(reversed(recent)),"stages":list(reversed(stages)),"retained_limit":LIMIT,"client_values_are_observations":True,"host_authenticated":False}
