"""Install only the human-review UI, without changing delivery authorization."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import time

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None

def integrate(extension, module, hold, marker, host, backup):
    extension, module, hold, marker, host, backup = map(Path, (extension,module,hold,marker,host,backup))
    if marker.exists():
        raise RuntimeError("UI-only installation requires delivery disabled")
    guard = (digest(hold), digest(marker), digest(host))
    if guard[2] is None:
        raise RuntimeError("Native host missing")
    payload = module.read_bytes()
    names = ("popup.html","popup.js","worker.js")
    original = {n:(extension/n).read_bytes() for n in names}
    old_script = b'<script src="popup.js"></script>'
    new_script = b'<script src="human-review.js"></script>'+old_script
    popup_hook = b'\nACPHumanReview.mount(chrome,document);\n'
    worker_hook = b'\nif(typeof importScripts==="function"){importScripts("human-review.js");ACPHumanReview.startBadge(chrome);}\n'
    existing = (extension/"human-review.js").exists()
    if existing:
        if (extension/"human-review.js").read_bytes()==payload and new_script in original["popup.html"] and popup_hook in original["popup.js"] and worker_hook in original["worker.js"]:
            return "ALREADY_INSTALLED"
        raise RuntimeError("Existing or partial installation requires review")
    if original["popup.html"].count(old_script)!=1 or any(b"ACPHumanReview" in x or b"human-review.js" in x for x in original.values()):
        raise RuntimeError("Unexpected extension layout")
    new = {"popup.html":original["popup.html"].replace(old_script,new_script),"popup.js":original["popup.js"]+popup_hook,"worker.js":original["worker.js"]+worker_hook,"human-review.js":payload}
    with tempfile.TemporaryDirectory() as td:
        for n,data in new.items():
            p=Path(td)/n
            p.write_bytes(data)
            if n.endswith(".js"):
                subprocess.run(["node","--check",str(p)],check=True)
    backup.mkdir(parents=True,exist_ok=False)
    for n,data in original.items():
        (backup/n).write_bytes(data)
    changed=[]
    try:
        for n in ("human-review.js","popup.js","worker.js","popup.html"):
            if (digest(hold),digest(marker),digest(host))!=guard:
                raise RuntimeError("Protection state changed during installation")
            p=extension/n
            tmp=p.with_name(p.name+".review-tmp")
            tmp.write_bytes(new[n])
            os.replace(tmp,p)
            changed.append(n)
        if (digest(hold),digest(marker),digest(host))!=guard:
            raise RuntimeError("Protection state changed")
        assert all((extension/n).read_bytes()==v for n,v in new.items())
    except BaseException:
        for n in reversed(changed):
            p=extension/n
            if n in original:
                tmp=p.with_name(p.name+".review-rollback")
                tmp.write_bytes(original[n])
                os.replace(tmp,p)
            else:
                p.unlink(missing_ok=True)
        raise
    return "UI_ONLY_INSTALLED"

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--extension",type=Path,required=True)
    p.add_argument("--module",type=Path,default=Path(__file__).with_name("human-review.js"))
    p.add_argument("--hold",type=Path,required=True)
    p.add_argument("--marker",type=Path,required=True)
    p.add_argument("--host",type=Path,required=True)
    p.add_argument("--backup",type=Path,required=True)
    a=p.parse_args()
    print(integrate(a.extension,a.module,a.hold,a.marker,a.host,a.backup))
