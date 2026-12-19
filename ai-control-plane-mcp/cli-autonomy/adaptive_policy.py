"""Backward-compatible adaptive admission policy.

Two mutually exclusive modes:

* legacy fixed integer mode: `workers` is a plain positive integer and no
  adaptive admission happens (existing bridge behaviour, no arbitrary cap).
* adaptive mode: `workers` is a mapping with `minimum`/`maximum` and optional
  resource bounds. `maximum` may be omitted (auto = no arbitrary cap) but the
  resource headroom from `adaptive_resources.additional_capacity` still bounds
  admission, so there is never unchecked oversubscription.

Config is operator-local; parse is strict and fail-closed. Hot reload is
atomic: a failed parse leaves the previous policy in place and denies new
adaptive admissions until a valid config is present.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Any
import math

GIB = 1024 ** 3


class PolicyError(ValueError):
    pass


@dataclass(frozen=True)
class AdaptivePolicy:
    mode: str  # "legacy" | "adaptive"
    workers: int  # legacy fixed count, or adaptive minimum
    minimum: int = 2
    maximum: int | None = None
    cpu_percent: float = 85
    ram_percent: float = 80
    reserve_cores: float = 2
    reserve_ram: int = 4 * GIB
    reserve_disk: int = 2 * GIB
    up_cooldown: float = 10
    down_cooldown: float = 120
    provider_slots: int | None = None
    max_disk_io_bps: int | None = None
    max_network_bps: int | None = None
    enabled: bool = True
    low_memory_workspaces: tuple[str, ...] = ()

    def is_adaptive(self) -> bool:
        return self.mode == "adaptive"

    def as_resources_policy(self):
        from adaptive_resources import Policy
        return Policy(
            minimum=self.minimum,
            maximum=self.maximum,
            cpu_percent=self.cpu_percent,
            ram_percent=self.ram_percent,
            reserve_cores=self.reserve_cores,
            reserve_ram=self.reserve_ram,
            reserve_disk=self.reserve_disk,
            up_cooldown=self.up_cooldown,
            down_cooldown=self.down_cooldown,
            provider_slots=self.provider_slots,
            max_disk_io_bps=self.max_disk_io_bps,
            max_network_bps=self.max_network_bps,
        )


def _is_int(v: Any) -> bool:
    return type(v) is int


def parse_adaptive_policy(config: Mapping[str, Any]) -> AdaptivePolicy:
    """Parse config into an AdaptivePolicy, fail-closed on invalid input."""
    workers = config.get("adaptive_scheduler", config.get("workers", 2))
    if _is_int(workers) and workers >= 1:
        return AdaptivePolicy(mode="legacy", workers=workers, minimum=workers)
    if isinstance(workers, Mapping):
        return _parse_adaptive_mapping(workers, config)
    raise PolicyError("workers must be a positive integer or an adaptive mapping")


def _parse_adaptive_mapping(mapping: Mapping[str, Any], config: Mapping[str, Any]) -> AdaptivePolicy:
    def get(name, default):
        return mapping[name] if name in mapping else config.get(name, default)

    minimum = get("minimum", 2)
    if not _is_int(minimum) or minimum < 1:
        raise PolicyError("adaptive minimum must be a positive integer")

    maximum = get("maximum", None)
    if maximum is not None:
        if not _is_int(maximum) or maximum < minimum:
            raise PolicyError("adaptive maximum must be an integer >= minimum")

    cpu_percent = float(get("cpu_percent", 85))
    ram_percent = float(get("ram_percent", 80))
    if not 0 < cpu_percent <= 100 or not 0 < ram_percent <= 100:
        raise PolicyError("resource percentage out of range")

    reserve_cores = float(get("reserve_cores", 2))
    reserve_ram = int(get("reserve_ram", 4 * GIB))
    reserve_disk = int(get("reserve_disk", 2 * GIB))
    up_cooldown = float(get("up_cooldown", 10))
    down_cooldown = float(get("down_cooldown", 120))
    if not all(math.isfinite(x) for x in (reserve_cores, reserve_ram, reserve_disk, up_cooldown, down_cooldown)) or min(reserve_cores, reserve_ram, reserve_disk, up_cooldown, down_cooldown) < 0:
        raise PolicyError("negative reserve/cooldown")

    provider_slots = get("provider_slots", None)
    if provider_slots is not None:
        if not _is_int(provider_slots) or provider_slots < 1:
            raise PolicyError("provider slots must be a positive integer")

    io_limit=get('max_disk_io_bps',None);net_limit=get('max_network_bps',None)
    for v in (io_limit,net_limit):
        if v is not None and (not _is_int(v) or v<=0):raise PolicyError('IO/network ceilings must be positive integers or null')
    enabled = get("enabled", True)
    if type(enabled) is not bool: raise PolicyError("enabled must be boolean")

    low_memory=get("low_memory_workspaces",[])
    if not isinstance(low_memory,list) or any(type(x) is not str or not x or x not in config.get("workspaces",{}) for x in low_memory) or len(set(low_memory))!=len(low_memory):
        raise PolicyError("low_memory_workspaces must be unique configured workspace names")
    return AdaptivePolicy(
        mode="adaptive",
        workers=minimum,
        minimum=minimum,
        maximum=maximum,
        cpu_percent=cpu_percent,
        ram_percent=ram_percent,
        reserve_cores=reserve_cores,
        reserve_ram=reserve_ram,
        reserve_disk=reserve_disk,
        up_cooldown=up_cooldown,
        down_cooldown=down_cooldown,
        provider_slots=provider_slots,
        max_disk_io_bps=io_limit,
        max_network_bps=net_limit,
        enabled=enabled,
        low_memory_workspaces=tuple(sorted(low_memory)),
    )


def effective_workers(policy: AdaptivePolicy) -> int:
    """Logical worker target: legacy fixed count or adaptive minimum."""
    return policy.workers
