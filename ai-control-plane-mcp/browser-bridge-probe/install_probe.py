"""Install isolated read-only probe for current Windows user. No browser launch."""
import json,os,shutil,subprocess,sys,tempfile,winreg
from pathlib import Path
ROOT=Path(__file__).resolve().parent
NAME="com.acp.browser_bridge_probe"
ORIGIN="chrome-extension://ednfaoacnohfhldfgmpgjmnbkohnmfdk/"
KEY='Software\\Microsoft\\Edge\\NativeMessagingHosts\\'+NAME
def main():
    dest=Path(os.environ["LOCALAPPDATA"])/"ACP-Browser-Bridge-Probe-0.1"
    manifest=dest/"native-host.json"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,KEY) as k:
            old=winreg.QueryValueEx(k,None)[0]
            if old!=str(manifest):raise RuntimeError("Existing registration differs")
    except FileNotFoundError:pass
    if dest.exists():raise RuntimeError("Probe directory already exists; inspect before replacing")
    csc=Path(os.environ["WINDIR"])/"Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with tempfile.TemporaryDirectory(prefix="acp-probe-stage-",dir=dest.parent) as d:
        p=Path(d)/"probe";p.mkdir()
        shutil.copytree(ROOT/"extension",p/"extension")
        shutil.copyfile(ROOT/"host.py",p/"host.py")
        (p/"python-path.txt").write_text(sys.executable,encoding="utf-8")
        subprocess.run([str(csc),"/nologo","/target:exe","/out:"+str(p/"host.exe"),str(ROOT/"Launcher.cs")],check=True,timeout=30)
        (p/"native-host.json").write_text(json.dumps({"name":NAME,"description":"ACP read-only transport probe","path":str(dest/"host.exe"),"type":"stdio","allowed_origins":[ORIGIN]},indent=2),encoding="utf-8")
        p.rename(dest)
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,KEY) as k:
        winreg.SetValueEx(k,None,0,winreg.REG_SZ,str(manifest))
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,KEY) as k:
        assert winreg.QueryValueEx(k,None)[0]==str(manifest)
    print("PROBE_INSTALLED",str(dest/"extension"))
    print("EXTENSION_ID",ORIGIN.split("/")[2])
    print("REGISTRY",KEY)
if __name__=="__main__":main()
