"""Verify paginated MCP batch results without sending ACK or modifying state."""
import hashlib,json,re

def verify_pages(fetch,batch,event,digest,max_pages=10000):
    if not re.fullmatch(r"[0-9a-f]{64}",digest):raise ValueError("Invalid digest")
    if event!="evt_"+hashlib.sha256(("acp-batch-v1:"+batch).encode()).hexdigest():raise ValueError("Invalid event")
    cursor={"index":0,"offset":0};parts=[];total=None
    for _ in range(max_pages):
        p=fetch(batch,dict(cursor))
        if p["batch_id"]!=batch or p["event_id"]!=event or p["result_digest"]!=digest:raise ValueError("Identity mismatch")
        if type(p["total"]) is not int or p["total"]<1:raise ValueError("Invalid total")
        if total is None:total=p["total"]
        if total!=p["total"]:raise ValueError("Total changed")
        i,o=cursor["index"],cursor["offset"]
        if p["index"]!=i or p["offset"]!=o or i>=total:raise ValueError("Unexpected cursor")
        f=p["result_json_fragment"]
        if not isinstance(f,str) or not f:raise ValueError("Empty fragment")
        if o==0:parts.append("")
        if len(parts)!=i+1 or len(parts[i])!=o:raise ValueError("Fragment gap")
        parts[i]+=f
        n=p["next"]
        if n is None:
            if i!=total-1:raise ValueError("Truncated result")
            break
        if n not in ({"index":i,"offset":o+len(f)},{"index":i+1,"offset":0}):raise ValueError("Noncontiguous cursor")
        cursor=n
    else:raise ValueError("Page limit exceeded")
    raw="["+",".join(parts)+"]"
    if hashlib.sha256(raw.encode("utf-8")).hexdigest()!=digest:raise ValueError("Digest mismatch")
    rows=json.loads(raw)
    if len(rows)!=total or any(not isinstance(r,dict) or not isinstance(r.get("id"),str) or not r["id"] for r in rows):raise ValueError("Invalid result")
    if len({r["id"] for r in rows})!=total:raise ValueError("Duplicate job")
    terminal={"SUCCEEDED","FAILED","CANCELLED"}
    if any(r.get("status") not in terminal for r in rows):raise ValueError("Nonterminal result")
    return {"batch_id":batch,"event_id":event,"result_digest":digest,"total":total,"all_succeeded":all(r["status"]=="SUCCEEDED" and type(r.get("code")) is int and r["code"]==0 for r in rows),"results":rows}
