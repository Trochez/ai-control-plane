"""V5: bounded whitespace normalization; V4 remains historically unchanged."""
import re
import structured_output_gateway as old
from structured_output_gateway import OutputError,need,schema,sha,vocabulary,MAX_RAW
def decode(raw,labels):
    need(isinstance(raw,str) and 0<len(raw)<=MAX_RAW and "\x00" not in raw,"OUTPUT_SIZE_OR_TYPE_INVALID")
    # Only ASCII SP/TAB/CR on otherwise empty LF-delimited lines.
    # No correction of nonempty lines, identifiers, JSON or analysis text.
    s=raw.strip()
    match=re.fullmatch(r"```(?:json|text)?\r?\n([\s\S]+?)\r?\n```",s)
    body=match.group(1) if match else s
    if body.startswith(("{","[","ACP_PROJECT_PILOT_BLOCKED")):
        return old.decode(raw,labels)
    lines=body.split("\n")
    removed=[i+1 for i,line in enumerate(lines) if not line.strip(" \t\r")]
    need(len(removed)<=32,"BLANK_LINE_LIMIT_EXCEEDED")
    if not removed:return old.decode(raw,labels)
    cleaned="\n".join(line for line in lines if line.strip(" \t\r"))
    parsed=old.decode(cleaned,labels)
    # Report outer formatting and blank-line positions explicitly.
    prefix=[]
    if s!=raw:prefix.append("OUTER_WHITESPACE")
    if match:prefix.append("SINGLE_OUTER_FENCE")
    parsed["transformations"]=prefix+["EMPTY_RECORD_LINES_REMOVED:"+",".join(map(str,removed))]+parsed["transformations"]
    parsed["raw_sha256"]=sha(raw)
    return parsed
