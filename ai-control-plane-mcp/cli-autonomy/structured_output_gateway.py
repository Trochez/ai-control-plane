"""Adapter-independent structured-output gateway: pure parser, schema and audit.
No tool execution, network, semantic rewriting, identifier guessing or retries.
The caller supplies an immutable locally admitted reference vocabulary.
"""
import hashlib,json,re
from dataclasses import dataclass
import evidence_engine as evidence
MAX_RAW=12000
class OutputError(ValueError):
    def __init__(self,code):
        self.code=code
        super().__init__(code)
def need(ok,code):
    if not ok:raise OutputError(code)
def vocabulary(labels):
    need(isinstance(labels,(tuple,list)) and 1<=len(labels)<=12 and all(isinstance(x,str) and re.fullmatch(r"[A-Z][A-Z_]{2,30}",x) for x in labels) and len(set(labels))==len(labels),"INVALID_CONTRACT_VOCABULARY")
    return list(labels)
def schema(labels):
    labels=vocabulary(labels)
    return {"type":"object","additionalProperties":False,"required":["findings"],"properties":{"findings":{"type":"array","minItems":len(labels),"maxItems":len(labels),"items":{"type":"object","additionalProperties":False,"required":["reference","analysis"],"properties":{"reference":{"type":"string","enum":labels},"analysis":{"type":"string","minLength":25,"maxLength":1200}}}}}}
def sha(text):return hashlib.sha256(text.encode("utf-8")).hexdigest()
def decode(raw,labels):
    labels=vocabulary(labels)
    need(isinstance(raw,str) and 0<len(raw)<=MAX_RAW and "\x00" not in raw,"OUTPUT_SIZE_OR_TYPE_INVALID")
    # Single outer fence is a bounded, explicitly logged formatting transform.
    s=raw.strip();transforms=[]
    if s!=raw:transforms.append("OUTER_WHITESPACE")
    match=re.fullmatch(r"```(?:json|text)?\r?\n([\s\S]+?)\r?\n```",s)
    if match:s=match.group(1);transforms.append("SINGLE_OUTER_FENCE")
    if s.startswith("ACP_PROJECT_PILOT_BLOCKED"):raise OutputError("MODEL_REPORTED_BLOCKED")
    if s.startswith(("{","[")):
        try:a=evidence.decode(s)
        except (ValueError,TypeError) as ex:raise OutputError("ANALYSIS_JSON_INVALID") from ex
        need(isinstance(a,dict) and set(a)=={"findings"} and isinstance(a["findings"],list),"ANALYSIS_SCHEMA_INVALID")
        rows=a["findings"];format="json"
    else:
        rows=[];format="records"
        for line in s.splitlines():
            # Exactly one record per line, reference then one pipe, no bullets.
            need("|" in line,"RECORD_SYNTAX_INVALID")
            ref,analysis=line.split("|",1)
            need(ref==ref.strip() and "|" not in analysis,"RECORD_SYNTAX_INVALID")
            rows.append({"reference":ref,"analysis":analysis})
        transforms.append("RECORDS_TO_JSON")
    need(len(rows)==len(labels),"FINDING_COUNT_INVALID")
    seen=set();texts=set();by={}
    for row in rows:
        need(isinstance(row,dict) and set(row)=={"reference","analysis"},"FINDING_SCHEMA_INVALID")
        ref=row["reference"];text=row["analysis"]
        need(isinstance(ref,str) and ref in labels,"UNKNOWN_REFERENCE")
        need(ref not in seen,"DUPLICATE_REFERENCE")
        need(isinstance(text,str) and 25<=len(text.strip())<=1200 and not any(ord(c)<32 for c in text),"ANALYSIS_LENGTH_OR_CONTROL_INVALID")
        need(text.strip() not in texts,"DUPLICATE_ANALYSIS")
        seen.add(ref);texts.add(text.strip());by[ref]=row
    need(seen==set(labels),"INCOMPLETE_REFERENCE_COVERAGE")
    if [r["reference"] for r in rows]!=labels:transforms.append("CANONICAL_ORDER")
    canonical=evidence.canonical({"findings":[by[x] for x in labels]})
    return {"format":format,"transformations":transforms,"raw_sha256":sha(raw),"canonical_sha256":sha(canonical),"canonical":canonical,"findings":[by[x] for x in labels]}
