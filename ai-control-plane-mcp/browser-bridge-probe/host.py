"""Native Messaging qualification only. No write, send, or execution RPC."""
import json,os,re,sqlite3,struct,sys
from pathlib import Path
MAX=4096
def read_exact(s,n):
    b=s.read(n)
    if len(b)!=n:raise ValueError("truncated")
    return b
def probe(m):
    if not isinstance(m,dict) or set(m)!={"op","nonce"} or m["op"]!="probe" or not isinstance(m["nonce"],str) or not re.fullmatch(r"[0-9a-f-]{36}",m["nonce"]):
        return {"ok":False,"error":"INVALID_REQUEST"}
    b=Path(os.environ["LOCALAPPDATA"])/"ACP-CLI-Autonomy-v2"
    c=json.loads((b/"config.json").read_text(encoding="utf-8-sig"))
    p=Path(c["state_dir"])/"normal-batches.sqlite3"
    policy=c["normal_batches"]
    urls=policy["browser_chats"]
    spaces=policy["workspaces"]
    if spaces!=["test"] or not urls:raise ValueError("test policy required")
    with sqlite3.connect(p.resolve(strict=True).as_uri()+"?mode=ro",uri=True,timeout=2) as d:
        d.execute("PRAGMA query_only=ON")
        n=d.execute("SELECT count(*) FROM batches b JOIN normal_origin o ON o.batch=b.id WHERE b.state='COMPLETE' AND o.ack IS NULL AND o.url IN ("+",".join("?" for _ in urls)+") AND NOT EXISTS (SELECT 1 FROM members m WHERE m.batch=b.id AND m.workspace!='test')",urls).fetchone()[0]
    return {"ok":True,"protocol":1,"nonce":m["nonce"],"pending_test_batches":n,"browser_hold":(p.parent/"normal-chat-browser-hold.json").exists(),"mode":"READ_ONLY"}
def main():
    s=sys.stdin.buffer;o=sys.stdout.buffer
    while True:
        h=s.read(4)
        if not h:return
        try:
            if len(h)!=4:raise ValueError("header")
            n=struct.unpack("<I",h)[0]
            if not 0<n<=MAX:return
            m=json.loads(read_exact(s,n).decode("utf-8"))
            r=probe(m)
        except Exception:r={"ok":False,"error":"PROBE_FAILED"}
        raw=json.dumps(r,separators=(",",":")).encode()
        o.write(struct.pack("<I",len(raw))+raw);o.flush()
if __name__=="__main__":main()
