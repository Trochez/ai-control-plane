"""Optional local GPU telemetry. Absence is unknown, never zero or unlimited."""
import os,subprocess
from pathlib import Path

def available_vram():
    # AMD sysfs reports actual memory; use the smallest visible device headroom
    # rather than summing fragmented device memory without affinity.
    if os.name!="nt":
        try:
            cards=list(Path("/sys/class/drm").glob("card*/device/mem_info_vram_total"))
            vals=[int(p.read_text())-int(p.with_name("mem_info_vram_used").read_text()) for p in cards]
            if vals and all(v>=0 for v in vals):return min(vals)
        except (ValueError,OSError):pass
    try:
        import pynvml as n
        n.nvmlInit()
        try:
            vals=[n.nvmlDeviceGetMemoryInfo(n.nvmlDeviceGetHandleByIndex(i)).free for i in range(n.nvmlDeviceGetCount())]
            if vals:return min(vals)
        finally:n.nvmlShutdown()
    except Exception:pass
    # No PATH lookup, no shell, no mandatory vendor runtime. WSL native driver
    # location is optional; Linux installation may have /usr/bin/nvidia-smi.
    paths=[Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32"/"nvidia-smi.exe"] if os.name=="nt" else [Path("/usr/bin/nvidia-smi"),Path("/usr/lib/wsl/lib/nvidia-smi")]
    for p in paths:
        try:
            if not p.is_file():continue
            r=subprocess.run([str(p),"--query-gpu=memory.free","--format=csv,noheader,nounits"],capture_output=True,text=True,timeout=2,check=True,stdin=subprocess.DEVNULL)
            vals=[int(s.strip())*1024**2 for s in r.stdout.splitlines() if s.strip()]
            if vals and all(v>=0 for v in vals):return min(vals)
        except (ValueError,OSError,subprocess.SubprocessError):continue
    return None
