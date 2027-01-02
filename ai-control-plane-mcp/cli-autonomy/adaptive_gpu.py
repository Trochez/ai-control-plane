"""Optional local per-device GPU telemetry; absence is unknown, not unlimited.

Device IDs are vendor-qualified PCI addresses (AMD) or physical GPU UUIDs
(NVIDIA), not mutable enumeration indices. This is observational telemetry,
not a process affinity or isolation mechanism. Never combine fragmented VRAM.
"""
import acp_background
import os,re,subprocess
from pathlib import Path

MIB=1024**2
PCI=re.compile(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]")
UUID=re.compile(r"GPU-[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")
def device(vendor,identity,total,free,source):
    if vendor=="amd":
        if not PCI.fullmatch(identity):raise ValueError("Invalid PCI device identity")
    elif vendor=="nvidia":
        if not UUID.fullmatch(identity):raise ValueError("Invalid GPU UUID")
    else:raise ValueError("Unknown GPU telemetry backend")
    if type(total) is not int or type(free) is not int or not 0<=free<=total or not 0<total<=2**60:
        raise ValueError("Invalid VRAM measurement")
    return {"id":vendor+":"+identity.lower(),"vendor":vendor,"total_bytes":total,"free_bytes":free,"source":source}

def parse_smi(text):
    rows=[]
    for line in text.splitlines():
        if not line.strip():continue
        identity,total,free=(x.strip() for x in line.split(","))
        rows.append(device("nvidia",identity,int(total)*MIB,int(free)*MIB,"nvidia-smi"))
    if len({r["id"] for r in rows})!=len(rows):raise ValueError("Duplicate GPU UUID")
    return rows

def amd_devices(root=Path("/sys/class/drm")):
    rows=[];seen=set()
    for p in sorted(root.glob("card*/device/mem_info_vram_total"),key=str):
        pci=p.parent.resolve().name.lower()
        if pci in seen:continue
        # Do not guess vendor from the presence of a VRAM file.
        if p.with_name("vendor").read_text().strip().lower()!="0x1002":continue
        total=int(p.read_text());used=int(p.with_name("mem_info_vram_used").read_text())
        rows.append(device("amd",pci,total,total-used,"sysfs"));seen.add(pci)
    return rows

def nvidia_devices():
    try:
        import pynvml as n
        n.nvmlInit()
        try:
            rows=[]
            for i in range(n.nvmlDeviceGetCount()):
                h=n.nvmlDeviceGetHandleByIndex(i);identity=n.nvmlDeviceGetUUID(h)
                if isinstance(identity,bytes):identity=identity.decode("ascii")
                m=n.nvmlDeviceGetMemoryInfo(h)
                rows.append(device("nvidia",identity,int(m.total),int(m.free),"nvml"))
            if len({r["id"] for r in rows})!=len(rows):raise ValueError("Duplicate GPU UUID")
            if rows:return rows
        finally:n.nvmlShutdown()
    except Exception:pass
    paths=[Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32"/"nvidia-smi.exe"] if os.name=="nt" else [Path("/usr/bin/nvidia-smi"),Path("/usr/lib/wsl/lib/nvidia-smi")]
    for p in paths:
        try:
            if not p.is_file():continue
            r=subprocess.run([str(p),"--query-gpu=uuid,memory.total,memory.free","--format=csv,noheader,nounits"],capture_output=True,text=True,timeout=2,check=True,stdin=subprocess.DEVNULL,creationflags=acp_background.console_flags())
            rows=parse_smi(r.stdout)
            if rows:return rows
        except (ValueError,OSError,subprocess.SubprocessError):continue
    return []

def inventory():
    rows=[];errors=[]
    if os.name!="nt":
        try:rows.extend(amd_devices())
        except (ValueError,OSError):errors.append("amd_measurement_unavailable")
    try:rows.extend(nvidia_devices())
    except (ValueError,OSError):errors.append("nvidia_measurement_unavailable")
    return {"devices":sorted(rows,key=lambda r:r["id"]),"errors":errors,
            "scope":"observed_supported_physical_devices_only","affinity_enforced":False}

def available_vram():
    # Conservative legacy headroom; not summed across devices. If a known
    # measurement failed, fail closed rather than pretend all devices were read.
    result=inventory()
    vals=[d["free_bytes"] for d in result["devices"]]
    return min(vals) if vals and not result["errors"] else None

if __name__=="__main__":
    import json
    print(json.dumps(inventory(),sort_keys=True))
