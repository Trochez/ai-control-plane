"""MON-02: bounded POSIX PTY acceptance with disposable queue, no live DB."""
import os,sys,tempfile,sqlite3,json,time,subprocess,select,signal,struct
from pathlib import Path
if os.name!="posix":raise SystemExit("POSIX PTY required")
import pty,fcntl,termios
HERE=Path(__file__).resolve().parent

def receive(fd,seconds):
    out=bytearray();end=time.monotonic()+seconds
    while time.monotonic()<end:
        ready,_,_=select.select([fd],[],[],max(0,end-time.monotonic()))
        if not ready:break
        try:b=os.read(fd,8192)
        except OSError:break
        if not b:break
        out.extend(b)
        if len(out)>262144:raise RuntimeError("PTY output bound exceeded")
    return bytes(out)

def resize(fd,cols,rows):
    fcntl.ioctl(fd,termios.TIOCSWINSZ,struct.pack("HHHH",rows,cols,0,0))

def main():
    with tempfile.TemporaryDirectory(prefix="acp-monitor-pty-") as t:
        root=Path(t);cfg=root/"config.json";db=root/"jobs-v2.sqlite3"
        cfg.write_text(json.dumps({"state_dir":str(root),"workers":2,"default_adapter":"fixture"}))
        with sqlite3.connect(db) as d:
            d.executescript("""CREATE TABLE jobs(id TEXT PRIMARY KEY,workspace TEXT,adapter TEXT,prompt TEXT,status TEXT,created REAL,finished REAL,code INT);
            CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT);CREATE TABLE recovery(job TEXT);""")
            d.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?)",("PTY_FIXTURE_JOB","fixture","fixture","not displayed","QUEUED",time.time(),None,None))
        master,slave=pty.openpty();resize(slave,100,25)
        env=dict(os.environ,TERM="xterm-256color",PYTHONIOENCODING="utf-8")
        p=subprocess.Popen([sys.executable,"-B",str(HERE/"monitor_adaptive.py"),"--config",str(cfg),"--interval","1","--page-seconds","2"],stdin=slave,stdout=slave,stderr=slave,env=env,close_fds=True,start_new_session=True)
        os.close(slave)
        try:
            first=receive(master,2.2)
            assert b"\x1b[?1049h" in first and b"PTY_FIXTURE_JOB" in first, "Initial interactive frame missing"
            assert first.count(b"\x1b[2J")==1,"Unexpected initial redraw count"
            steady=receive(master,2.1)
            assert b"\x1b[2J" not in steady and b"PTY_FIXTURE_JOB" not in steady, "Full redraw or repeated unchanged job"
            resize(master,24,5)
            narrow=receive(master,8.2)
            assert b"\x1b[2J" in narrow,"Resize not redrawn"
            assert b"Traceback" not in narrow,"Narrow terminal failed"
            resize(master,100,25)
            with sqlite3.connect(db) as d:
                d.execute("UPDATE jobs SET status='SUCCEEDED',finished=?,code=0 WHERE id='PTY_FIXTURE_JOB'",(time.time(),))
            final=receive(master,2.2)
            assert b"SUCCEEDED" in final,"Terminal transition missing"
            os.kill(p.pid,signal.SIGINT)
            restore=receive(master,2)
            p.wait(timeout=3)
            assert p.returncode==0 and b"\x1b[?25h" in restore and b"\x1b[?1049l" in restore,"Terminal restoration missing"
            print("MON02_POSIX_PTY_PASS initial=PASS differential=PASS resize=PASS terminal_transition=PASS ctrl_c_restore=PASS")
        finally:
            if p.poll() is None:
                p.kill();p.wait(timeout=3)
            os.close(master)
if __name__=="__main__":main()
