"""Resource admission primitives for the native ACP worker; no external commands."""
from __future__ import annotations
from dataclasses import dataclass
import math, time, shutil

GIB=1024**3

@dataclass(frozen=True)
class Policy:
    minimum: int=2
    maximum: int|None=None
    cpu_percent: float=85
    ram_percent: float=80
    reserve_cores: float=2
    reserve_ram: int=4*GIB
    reserve_disk: int=2*GIB
    up_cooldown: float=10
    down_cooldown: float=120
    provider_slots: int|None=None
    max_disk_io_bps: int|None=None
    max_network_bps: int|None=None
    def __post_init__(self):
        if type(self.minimum) is not int or self.minimum<1: raise ValueError("minimum")
        if self.maximum is not None and (type(self.maximum) is not int or self.maximum<self.minimum): raise ValueError("maximum")
        if not 0<self.cpu_percent<=100 or not 0<self.ram_percent<=100: raise ValueError("resource percentage")
        if min(self.reserve_cores,self.reserve_ram,self.reserve_disk,self.up_cooldown,self.down_cooldown)<0: raise ValueError("negative reserve/cooldown")
        if self.provider_slots is not None and (type(self.provider_slots) is not int or self.provider_slots<1): raise ValueError("provider slots")

@dataclass(frozen=True)
class Snapshot:
    cores: int
    cpu_percent: float
    ram_total: int
    ram_available: int
    disk_free: int
    vram_available: int|None=None
    sampled: float=0
    disk_io_bps: int|None=None
    network_bps: int|None=None
    def __post_init__(self):
        if self.cores<1 or not 0<=self.cpu_percent<=100 or not 0<=self.ram_available<=self.ram_total or self.disk_free<0: raise ValueError("invalid snapshot")

@dataclass(frozen=True)
class Cost:
    cpu_cores: float=.35
    ram: int=512*1024**2
    disk: int=128*1024**2
    vram: int=0
    provider: int=1
    def __post_init__(self):
        if not math.isfinite(self.cpu_cores) or self.cpu_cores<=0 or min(self.ram,self.disk)<=0 or min(self.vram,self.provider)<0: raise ValueError("invalid cost")

PROFILES={
    "llm":Cost(),
    "io":Cost(.5,768*1024**2,512*1024**2,0,1),
    "cpu":Cost(1.5,2*GIB,512*1024**2,0,1),
    "gpu":Cost(1,2*GIB,512*1024**2,2*GIB,1),
    "unknown":Cost(1,2*GIB,512*1024**2,0,1)
}

def snapshot(path):
    """psutil observes the OS hosting this process, not the WSL gateway."""
    try:
        import psutil
    except ImportError:
        return None
    vm=psutil.virtual_memory()
    def counters():
        d=psutil.disk_io_counters();n=psutil.net_io_counters()
        return (d.read_bytes+d.write_bytes if d else None,n.bytes_sent+n.bytes_recv if n else None)
    before=counters();started=time.monotonic()
    cpu=psutil.cpu_percent(interval=.1)
    after=counters();dt=max(.001,time.monotonic()-started)
    rates=[int((b-a)/dt) if a is not None and b is not None and b>=a else None for a,b in zip(before,after)]
    return Snapshot(psutil.cpu_count() or 1,cpu,vm.total,vm.available,
                    shutil.disk_usage(path).free,sampled=time.time(),disk_io_bps=rates[0],network_bps=rates[1])

def additional_capacity(policy,snap,cost,running=0,provider_running=0,reserved=None):
    """Conservative incremental headroom. Never revoke existing running jobs.

    reserved accounts for admitted launches not yet reflected in OS metrics.
    GPU admissions fail closed when VRAM is unknown; no vendor is mandatory.
    """
    if snap is None: return 0,"metrics_unavailable"
    for limit,value,label in ((policy.max_disk_io_bps,snap.disk_io_bps,'disk_io'),(policy.max_network_bps,snap.network_bps,'network')):
        if limit is not None and (value is None or value>=limit):return 0,label+('_unknown' if value is None else '_pressure')
    if cost.vram and snap.vram_available is None:return 0,"gpu_metrics_unavailable"
    r=reserved or {}
    used=snap.cores*snap.cpu_percent/100
    cpu=max(0,min(snap.cores-policy.reserve_cores,snap.cores*policy.cpu_percent/100)-used-r.get("cpu",0))
    ram=max(0,min(snap.ram_available-policy.reserve_ram,snap.ram_available-snap.ram_total*(1-policy.ram_percent/100))-r.get("ram",0))
    disk=max(0,snap.disk_free-policy.reserve_disk-r.get("disk",0))
    limits={"cpu":math.floor(cpu/cost.cpu_cores),"ram":math.floor(ram/cost.ram),"disk":math.floor(disk/cost.disk)}
    if cost.vram:limits["vram"]=math.floor(max(0,snap.vram_available-r.get("vram",0))/cost.vram)
    if policy.provider_slots is not None and cost.provider:limits["provider"]=max(0,(policy.provider_slots-provider_running-r.get("provider",0))//cost.provider)
    if policy.maximum is not None:limits["configured_maximum"]=max(0,policy.maximum-running)
    reason=min(limits,key=limits.get)
    return max(0,limits[reason]),reason

class Scale:
    """Desired active-slot controller; actual admission still requires headroom."""
    def __init__(self,policy,clock=time.monotonic):
        self.policy=policy;self.clock=clock;self.target=policy.minimum
        self.last_up=-math.inf;self.idle_since=None
    def update(self,running,pending,headroom):
        now=self.clock()
        desired=max(running,min(running+pending,running+max(0,headroom)))
        if pending and desired>self.target and now-self.last_up>=self.policy.up_cooldown:
            self.target=desired;self.last_up=now
        if desired<self.target:
            if self.idle_since is None:self.idle_since=now
            if now-self.idle_since>=self.policy.down_cooldown:
                self.target=max(running,self.policy.minimum,desired)
        else:self.idle_since=None
        # target is logical capacity, not a permission to launch under pressure.
        return max(running,self.target)
