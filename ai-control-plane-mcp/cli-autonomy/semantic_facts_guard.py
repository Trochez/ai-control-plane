"""Narrow fact-sensitive output policy, not a general natural-language truth checker.
Native facts remain separately rendered with explicit IDs and units. Phase one
asks only for qualitative implications; phase two is architectural analysis.
"""
import re,unicodedata
from structured_output_gateway import OutputError,need
NUMBER_WORDS=re.compile(r"\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion|trillion|dozen|half|quarter|double|triple|twice|once)\b",re.I)
CONFLATION=re.compile(r"\b(?:checkpoint[s]?\s*[- ]\s*renewal[s]?|lease\s*[- ]\s*checkpoint[s]?)\b",re.I)
def validate(findings,phase):
    if phase!=1:return
    for finding in findings:
        text=unicodedata.normalize("NFKC",finding["analysis"])
        need(not CONFLATION.search(text),"FACT_ENTITY_CONFLATION")
        need(not any(unicodedata.category(c).startswith("N") for c in finding["analysis"]+text) and not NUMBER_WORDS.search(text),"FACT_NUMERIC_RESTATEMENT")
def statements(facts):
    if not facts:return []
    mapping=(
        ("RUN_DURATION","runtime_monotonic_s","seconds","Historical native monotonic runtime"),
        ("CHECKPOINT_COUNT","checkpoints_verified","checkpoints","Verified persisted checkpoints"),
        ("LEASE_RENEWAL_COUNT","renewal_count","renewals","Observed ticket lease renewals"),
        ("ORIGINAL_LEASE","original_lease_s","seconds","Original ticket lease"),
        ("READY_TO_HOST","ready_to_host_return_s","seconds","Batch ready to host return"),
        ("AFTER_ORIGINAL_EXPIRY","host_return_after_original_expiry_s","seconds","Host return after original lease expiry; not delivery latency"),
        ("READY_TO_ACK","ready_to_ack_s","seconds","Batch ready to review acknowledgment"),
    )
    return [{"fact_id":i,"value":facts[k],"unit":u,"meaning":m} for i,k,u,m in mapping]
def qualitative_projection(facts):
    # Fixed interpretation inputs from the pinned phase-one audit/qualification.
    # Numerical observations are delivered to the director, not rephrased by LLM.
    need(facts and facts["checkpoints_verified"]>0 and facts["renewal_count"]>0,"NATIVE_FACT_SOURCE_INVALID")
    return {
      "DURATION":"Historical native execution and verified checkpoint persistence succeeded. Ticket lease renewals are distinct from checkpoints. Host return after the original lease expiry is distinct from handoff latency after batch readiness. Explain what this demonstrates and what it cannot establish.",
      "SIMULATION":"The multi-day renewal test was simulated, not elapsed wall-clock time. Python regression tests and Node host simulations are distinct checks. Explain why simulation cannot establish uninterrupted real service.",
      "HOST_LIMITS":"Active-view continuation is opt-in and depends on successful polling before expiration. No automatic rearm after expiration. Closing or unloading the chat can prevent delivery. Origin authentication, live UI verification and unconditional durable wakeup are not established. Explain the implications and appropriate limits."
    }
