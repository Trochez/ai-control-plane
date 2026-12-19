"""Deterministic metrics derived from hash-pinned, independently audited source lines.
Not a new live measurement; provenance is the immutable audit report.
"""
from decimal import Decimal
import re
from structured_output_gateway import OutputError
def facts(manifest,phase):
    if phase!=1:return {}
    f=manifest["files"][0]
    lines=dict(f["excerpts"])
    try:
        long=lines[6];trace=lines[7]
        duration=re.search(r"([0-9]+(?:\.[0-9]+)?) s monotonic",long)
        checkpoints=re.search(r"(\d+) consecutive checkpoints, (\d+) persisted evidence hashes independently matched",long)
        renewals=re.search(r"LEASE_RENEWED compat count=(\d+)",trace)
        stamps=re.search(r"armed ([0-9]+(?:\.[0-9]+)?),.*?ready ([0-9]+(?:\.[0-9]+)?),.*?HOST_RETURNED=([0-9]+(?:\.[0-9]+)?), ACK=([0-9]+(?:\.[0-9]+)?)",trace)
        if not all((duration,checkpoints,renewals,stamps)):raise ValueError("source format")
        armed,ready,host,ack=map(Decimal,stamps.groups())
        run=Decimal(duration.group(1));lease=Decimal(1800)
        if not armed<=ready<=host<=ack or run<=0 or checkpoints.group(1)!=checkpoints.group(2):raise ValueError("inconsistent source")
        round3=lambda n:str(n.quantize(Decimal("0.001")))
        return {"basis":"hash-pinned independently audited prior native test, not a new live measurement","source":f["path"],"source_sha256":f["sha256"],"source_lines":[6,7],"runtime_monotonic_s":round3(run),"checkpoints_verified":int(checkpoints.group(2)),"renewal_count":int(renewals.group(1)),"original_lease_s":1800,"ready_to_host_return_s":round3(host-ready),"host_return_after_original_expiry_s":round3(host-armed-lease),"ready_to_ack_s":round3(ack-ready),"simulated_seven_days_is_real_wall_time":False,"host_return_is_authenticated_receipt":False}
    except (KeyError,ValueError,ArithmeticError,AttributeError) as ex:raise OutputError("NATIVE_FACT_SOURCE_INVALID") from ex
