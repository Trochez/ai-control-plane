"""Resource-aware dynamic worker admission (B03/B04) with D01 telemetry hooks.

No arbitrary four-worker cap. Legacy fixed-integer config is fully compatible.
Adaptive mode admits workers only when real headroom exists, reserves resources
atomically in SQLite before launch, and never oversubscribes. Stale or missing
metrics deny new adaptive admissions safely. Active jobs are preserved across
scale-down; cooldown and drain keep running jobs alive.
"""
from __future__ import annotations

import math
import os
import time
from dataclasses import dataclass, replace
from typing import Mapping, Any, Optional

from adaptive_resources import Policy as ResourcePolicy, Snapshot, Cost, Scale, additional_capacity, snapshot as os_snapshot
from adaptive_policy import AdaptivePolicy, PolicyError, parse_adaptive_policy
import adaptive_schema


GIB = 1024 ** 3


class AdmissionDenied(Exception):
    """Raised when a new adaptive admission must be denied."""


@dataclass(frozen=True)
class AdmissionDecision:
    admitted: bool
    reason: str
    headroom: int
    target: int
    running: int
    pending: int
    reserved: dict


class AdaptiveAdmission:
    """Admission controller bridging config, OS metrics, and the reservation ledger."""

    def __init__(self, config: Mapping[str, Any], clock=time.monotonic, worker_id: str | None = None):
        self.config = config
        self.clock = clock
        self.worker_id = worker_id or f"worker-{os.getpid()}"
        try:
            self.policy = parse_adaptive_policy(config)
        except PolicyError:
            self.policy = None
        self.scale_target = self.policy.workers if self.policy else 2
        self.last_up = -math.inf
        self.idle_since = None
        self.scale = Scale(self.policy.as_resources_policy(),clock) if self.policy and self.policy.is_adaptive() else None
        self.last_snapshot = None
        self._metric_cache = {}

    # -- config / policy -------------------------------------------------

    def is_adaptive(self) -> bool:
        return bool(self.policy and self.policy.is_adaptive() and self.policy.enabled)

    def effective_workers(self) -> int:
        return self.policy.workers if self.policy else 2

    # -- metrics ---------------------------------------------------------

    def observe(self, path: str) -> Optional[Snapshot]:
        """Return a fresh OS snapshot, or None if metrics are unavailable/stale."""
        try:
            volume=os.stat(path).st_dev
            cached=self._metric_cache.get(volume)
            # Reuse only a very recent sample; transactional reservations account
            # for admitted jobs not yet reflected in OS measurements.
            if cached is not None and 0<=time.time()-cached.sampled<=.5:
                return cached
            snap=os_snapshot(path)
            if snap is not None:self._metric_cache[volume]=snap
            return snap
        except Exception:
            return None

    # -- admission -------------------------------------------------------

    def admit(self, db, job_id: str, workspace: str, adapter: str,
              cost: Cost, path: str, running: int, pending: int,
              provider_running: int = 0) -> AdmissionDecision:
        """Decide whether a new job may launch.

        Legacy mode: always admits up to the fixed worker count (no resource
        gating, preserves existing behaviour).
        Adaptive mode: requires valid metrics, computes headroom, reserves
        resources atomically, and denies on pressure/stale metrics.
        """
        reserved = dict(adaptive_schema.active_reservations(db))

        if self.policy is None or (self.policy.is_adaptive() and not self.policy.enabled):
            raise AdmissionDenied("policy_invalid_or_disabled")
        if not self.is_adaptive():
            # Legacy fixed-integer mode: preserve existing behaviour exactly.
            return AdmissionDecision(
                admitted=True, reason="legacy_fixed", headroom=0,
                target=self.effective_workers(), running=running, pending=pending,
                reserved=reserved,
            )

        if self.policy is None:
            raise AdmissionDenied("policy_parse_failed")

        snap = self.observe(path)
        if snap is not None and cost.vram and snap.vram_available is None:
            from adaptive_gpu import available_vram
            snap=replace(snap,vram_available=available_vram())
        self.last_snapshot = snap
        if snap is None or not 0 <= time.time()-snap.sampled <= 5:
            # Stale/missing metrics: deny new adaptive admissions safely.
            raise AdmissionDenied("metrics_unavailable")

        rpolicy = self.policy.as_resources_policy()
        headroom, reason = additional_capacity(
            rpolicy, snap, cost,
            running=running,
            provider_running=provider_running,
            reserved={"cpu":reserved["cpu_cores"],"ram":reserved["ram_bytes"],"disk":reserved["disk_bytes"],"vram":reserved["vram_bytes"],"provider":reserved["provider_slots"]},
        )

        # Explicit operator opt-in: a single idle-host launch, never a global
        # concurrency cap or an override of CPU/disk/GPU/provider safeguards.
        # Preserve the original policy for every other workspace and launch.
        if (headroom==0 and reason=="ram" and running==0 and reserved["count"]==0
                and workspace in self.policy.low_memory_workspaces and not cost.vram
                and cost.ram<=2*GIB and snap.ram_available>=4*GIB):
            relaxed=replace(rpolicy,ram_percent=max(rpolicy.ram_percent,93),
                            reserve_ram=min(rpolicy.reserve_ram,9*GIB//4))
            spare,why=additional_capacity(relaxed,snap,cost,running=running,
                provider_running=provider_running,
                reserved={"cpu":reserved["cpu_cores"],"ram":reserved["ram_bytes"],"disk":reserved["disk_bytes"],"vram":reserved["vram_bytes"],"provider":reserved["provider_slots"]})
            if spare>=1:
                headroom,reason=1,"ram_single_idle_opt_in"
        self.scale_target = self.scale.update(running,pending,headroom)
        target = max(running, self.scale_target)
        # Minimum logical slots never override resource pressure.
        allowed = max(0, min(headroom, target - running))

        if allowed <= 0:
            return AdmissionDecision(
                admitted=False, reason=reason, headroom=headroom, target=target,
                running=running, pending=pending, reserved=reserved,
            )

        # Atomic reservation before launch (C01 ledger). Fail closed on conflict.
        ok = adaptive_schema.reserve(
            db, job_id, workspace, adapter,
            cost.cpu_cores, cost.ram, cost.disk, cost.vram, cost.provider,
        )
        if not ok:
            raise AdmissionDenied("reservation_conflict")

        return AdmissionDecision(
            admitted=True, reason=reason, headroom=headroom, target=target,
            running=running, pending=pending, reserved=reserved,
        )

    def release(self, db, job_id: str) -> None:
        adaptive_schema.release_reservation(db, job_id)
    def record_telemetry(self, db, running: int, pending: int, headroom: int,
                         target: int, reason: str, snap: Snapshot, note: str | None) -> None:
        adaptive_schema.record_telemetry(
            db, self.worker_id, running, pending, headroom, target, reason,
            snap.cpu_percent, snap.ram_available, snap.disk_free,
            snap.vram_available, note,
        )
