"""Fail-closed recovery policy. Does not change native authorization or send messages."""
from dataclasses import dataclass, replace
from enum import Enum

class Phase(str, Enum):
    PAUSED = "PAUSED"
    CONFIRMED = "CONFIRMED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    RECOVERY_VALIDATED = "RECOVERY_VALIDATED"

@dataclass(frozen=True)
class Incident:
    incident_id: str
    origin: str
    detected_at: float
    delivery_state: str
    phase: Phase = Phase.PAUSED
    confirmed_at: float | None = None

@dataclass(frozen=True)
class Observation:
    incident_id: str
    origin: str
    observed_at: float
    visible: bool
    challenge: bool
    ready: bool
    draft_empty: bool

@dataclass(frozen=True)
class NativeGate:
    hold_active: bool
    delivery_enabled: bool
    policy_allowed: bool

SAFE_BEFORE_SEND = frozenset({"UNCLAIMED", "PREPARING"})
MAX_OBSERVATION_AGE = 30.0

def detect(incident_id, origin, detected_at, delivery_state):
    if not incident_id or not origin or detected_at < 0:
        raise ValueError("Invalid incident")
    phase = Phase.PAUSED if delivery_state in SAFE_BEFORE_SEND else Phase.REVIEW_REQUIRED
    return Incident(incident_id, origin, detected_at, delivery_state, phase)

def confirm(incident, incident_id, confirmed_at):
    if incident.incident_id != incident_id or incident.phase != Phase.PAUSED:
        raise ValueError("Stale or nonrecoverable incident")
    if confirmed_at < incident.detected_at:
        raise ValueError("Confirmation predates incident")
    return replace(incident, phase=Phase.CONFIRMED, confirmed_at=confirmed_at)

def validate(incident, observation, gate, now, current_delivery_state):
    """Evaluate only; never clear a hold, enable delivery, or replay a message."""
    if gate.hold_active:
        return incident, "NATIVE_HOLD"
    if not gate.delivery_enabled:
        return incident, "NATIVE_DISABLED"
    if not gate.policy_allowed:
        return incident, "NATIVE_POLICY"
    if incident.delivery_state not in SAFE_BEFORE_SEND or current_delivery_state not in SAFE_BEFORE_SEND:
        return replace(incident, phase=Phase.REVIEW_REQUIRED), "NO_REPLAY"
    if incident.phase != Phase.CONFIRMED or incident.confirmed_at is None:
        return incident, "CONFIRMATION_REQUIRED"
    if observation.incident_id != incident.incident_id or observation.origin != incident.origin:
        return incident, "OBSERVATION_MISMATCH"
    if not incident.confirmed_at <= observation.observed_at <= now or now-observation.observed_at > MAX_OBSERVATION_AGE:
        return incident, "STALE_OBSERVATION"
    if observation.challenge:
        return replace(incident, phase=Phase.PAUSED, confirmed_at=None), "CHALLENGE_PRESENT"
    if not observation.visible or not observation.ready or not observation.draft_empty:
        return incident, "CHAT_NOT_READY"
    return replace(incident, phase=Phase.RECOVERY_VALIDATED), "VALIDATED_NOT_AUTHORIZATION"
