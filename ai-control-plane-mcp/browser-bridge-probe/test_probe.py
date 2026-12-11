"""Run on Windows; compiles in a temporary directory, no registration."""
import queue,threading,time,base64,hashlib,json,os,shutil,struct,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
ORIGIN="chrome-extension://ednfaoacnohfhldfgmpgjmnbkohnmfdk/"
def frame(m):
    raw=json.dumps(m).encode()
    return struct.pack("<I",len(raw))+raw
def decode(raw):
    out=[]
    while raw:
        assert len(raw)>=4
        n=struct.unpack("<I",raw[:4])[0];assert 0<n<=4096 and len(raw)>=4+n
        out.append(json.loads(raw[4:4+n]));raw=raw[4+n:]
    return out
def main():
    manifest=json.loads((ROOT/"extension/manifest.json").read_text())
    assert set(manifest["permissions"])=={"nativeMessaging","activeTab","scripting","storage"}
    assert not any(k in manifest for k in ("host_permissions","content_scripts"))
    h=hashlib.sha256(base64.b64decode(manifest["key"])).hexdigest()[:32]
    assert "chrome-extension://"+"".join(chr(97+int(x,16)) for x in h)+"/"==ORIGIN
    csc=Path(os.environ["WINDIR"])/"Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with tempfile.TemporaryDirectory(prefix="acp-native-probe-") as d:
        p=Path(d);exe=p/"host.exe"
        shutil.copyfile(ROOT/"host.py",p/"host.py")
        (p/"python-path.txt").write_text(sys.executable,encoding="utf-8")
        subprocess.run([str(csc),"/nologo","/target:exe","/out:"+str(exe),str(ROOT/"Launcher.cs")],check=True,timeout=30)
        nonce="12345678-1234-1234-1234-123456789abc"
        req={"op":"probe","nonce":nonce}
        def call(raw,origin=ORIGIN):
            return subprocess.run([str(exe),origin],input=raw,capture_output=True,timeout=15)
        r=call(frame(req)+frame({"op":"send","nonce":nonce})+frame({"op":"probe","nonce":"bad"}))
        assert r.returncode==0,(r.returncode,r.stderr)
        a,b,c=decode(r.stdout)
        assert a["ok"] and a["nonce"]==nonce and a["protocol"]==1 and a["mode"]=="READ_ONLY"
        assert b==c=={"ok":False,"error":"INVALID_REQUEST"}
        print("LIVE_READ_ONLY_PROBE",json.dumps(a))
        r=call(frame(req),"chrome-extension://aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/")
        assert r.returncode==3 and not r.stdout
        r=call(struct.pack("<I",4097));assert r.returncode==0 and not r.stdout
        r=call(struct.pack("<I",3)+b"xxx");assert decode(r.stdout)==[{"ok":False,"error":"PROBE_FAILED"}]
        proc=subprocess.Popen([str(exe),ORIGIN],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        q=queue.Queue()
        def receive():
            h=proc.stdout.read(4)
            q.put(json.loads(proc.stdout.read(struct.unpack("<I",h)[0])) if len(h)==4 else None)
        try:
            for _ in range(2):
                start=time.monotonic()
                threading.Thread(target=receive,daemon=True).start()
                proc.stdin.write(frame(req));proc.stdin.flush()
                reply=q.get(timeout=3)
                assert reply and reply["nonce"]==nonce and reply["ok"]
                print("OPEN_PIPE_PASS",round((time.monotonic()-start)*1000),"ms")
        finally:
            proc.stdin.close()
            try:proc.wait(timeout=3)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
        print("PASS manifest_scope stable_id compile live_db nonce reject_send reject_nonce reject_origin oversized_frame malformed_json")
if __name__=="__main__":main()
