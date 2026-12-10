import contextlib, importlib.util, io, json, sqlite3, tempfile, time, unittest
from unittest.mock import patch
from pathlib import Path
spec=importlib.util.spec_from_file_location("monitor_v5",Path(__file__).with_name("monitor_adaptive.py"))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.path=Path(self.tmp.name)/"jobs.sqlite3";self.now=time.time()
        self.db=sqlite3.connect(self.path);self.addCleanup(self.db.close)
        self.db.executescript("""CREATE TABLE jobs(id TEXT PRIMARY KEY,workspace TEXT,adapter TEXT,prompt TEXT,status TEXT,created REAL,finished REAL,code INT);
        CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT);
        CREATE TABLE recovery(job TEXT);
        CREATE TABLE job_watchdog(job TEXT PRIMARY KEY,pid INT,started REAL,last_progress REAL,steps INT,idle_seconds REAL,state TEXT,observed REAL);
        CREATE TABLE acp_job_lifecycle(job_id TEXT PRIMARY KEY,phase TEXT,attempts INT,not_before REAL,pid INT,born REAL,updated REAL,metrics TEXT);
        CREATE TABLE acp_job_checkpoints(job_id TEXT,step INT,observed REAL,kind TEXT,artifact_hash TEXT,evidence_hash TEXT);
        CREATE TABLE acp_graph_nodes(graph_id TEXT,name TEXT,job_id TEXT,signature TEXT);
        CREATE TABLE acp_graph_edges(job_id TEXT,prerequisite TEXT);
        CREATE TABLE acp_provider_backoff(adapter TEXT,until_ts REAL,probe_job TEXT);
        """)
    def job(self,i,state,workspace="w",prompt="p",started=None,finished=None):
        self.db.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?)",(i,workspace,"forge",prompt,state,self.now-120,finished,0 if state=="SUCCEEDED" else None))
        if started:self.db.execute("INSERT INTO job_watchdog VALUES(?,?,?,?,?,?,?,?)",(i,1,started,None,0,0,"RUNNING",self.now))
        self.db.commit()
    def snap(self,**kw):return m.snapshot(self.path,self.now,**kw)
    def test_active_only_default(self):
        self.job("a","RUNNING");self.job("b","QUEUED");self.job("old","FAILED","other")
        s=self.snap()
        self.assertEqual({j["id"] for j in s["selected"]},{"a","b"})
        self.assertEqual([j["id"] for j in self.snap(workspace="other")["selected"]],[])
        p={};_,cards,foot=m.render(s,{"workers":2},self.now,p)
        self.assertNotIn("old","\n".join(x for c in cards for x in c));self.assertEqual(foot,[])
        self.db.execute("UPDATE jobs SET status='FAILED',finished=?,code=1 WHERE id='a'",(self.now,));self.db.commit()
        s=m.snapshot(self.path,self.now+1,p["tracked"]);_,cards,foot=m.render(s,{"workers":2},self.now+1,p)
        self.assertTrue(any("FAILED" in f for f in foot));self.assertFalse(any(c[0].startswith("FAILED") for c in cards))
    def test_exact_terminal_selected_no_card(self):
        self.job("old","SUCCEEDED",finished=self.now-10)
        s=self.snap(job_id="old")
        self.assertFalse(s["selected"])
        _,cards,foot=m.render(s,{"workers":2},self.now,{},job_id="old")
        self.assertTrue(any("SUCCEEDED" in f for f in foot))
    def test_graph_completion_and_dependency(self):
        for i in range(4):
            self.job("s"+str(i),"SUCCEEDED",started=self.now-100+i*10,finished=self.now-80+i*10)
            self.db.execute("INSERT INTO acp_graph_nodes VALUES(?,?,?,?)",("g","node"+str(i),"s"+str(i),"sig"))
        self.job("x","RUNNING",started=self.now-10)
        self.db.execute("INSERT INTO acp_graph_nodes VALUES(?,?,?,?)",("g","x","x","sig"))
        self.job("y","QUEUED")
        self.db.execute("INSERT INTO acp_graph_nodes VALUES(?,?,?,?)",("g","y","y","sig"));self.db.execute("INSERT INTO acp_graph_edges VALUES('y','x')");self.db.commit()
        s=self.snap(graph_id="g");g=s["graphs"]["g"]
        self.assertEqual(g["counts"]["SUCCEEDED"],4);self.assertEqual(g["total"],6);self.assertEqual(len(s["selected"]),2)
        self.assertEqual(s["selected"][1]["deps"][0]["name"],"x")
        self.assertIsNotNone(g["rate"])
        _,cards,_=m.render(s,{"workers":2},self.now,{})
        self.assertIn("66.7%",cards[0][0])
    def test_history_not_enough(self):
        self.job("a","RUNNING",started=self.now-10)
        self.assertIsNone(self.snap()["selected"][0]["eta"])
        for i in range(5):self.job(str(i),"SUCCEEDED",started=self.now-100-i,finished=self.now-60)
        j=self.snap()["selected"][0];self.assertIsNotNone(j["eta"]);self.assertEqual(j["eta_basis"],"mismo prompt/workspace/CLI")
    def test_checkpoint_eta_uses_exact_evidence(self):
        self.job("a","RUNNING",started=self.now-20)
        self.db.execute("INSERT INTO acp_job_checkpoints VALUES(?,?,?,?,?,?)",("a",1,self.now-2,"artifact",None,"hash"))
        for i in range(5):
            k="h"+str(i);self.job(k,"SUCCEEDED",started=self.now-100,finished=self.now-50)
            self.db.execute("INSERT INTO acp_job_checkpoints VALUES(?,?,?,?,?,?)",(k,1,self.now-70,"artifact",None,"hash"))
        self.db.commit()
        j=self.snap()["selected"][0];self.assertEqual(j["eta"][0],18);self.assertTrue(j["eta_basis"].startswith("checkpoint equivalente"))
    def test_unit_eta(self):
        r={"completed":5,"total":10,"advanced":self.now,"samples":"[[2,1],[4,2],[6,3]]"}
        self.assertEqual(m.unit_eta(r,self.now)[0],10)
        self.assertIsNone(m.unit_eta(r,self.now+1000))
    def test_differential_redraw(self):
        s=io.StringIO();screen=m.StableScreen(s);screen.enabled=True
        screen.draw(["one","two"],80,25);s.seek(0);s.truncate(0)
        screen.draw(["one","new"],80,25);out=s.getvalue()
        self.assertNotIn("\x1b[2J",out);self.assertNotIn("one",out);self.assertIn("\x1b[2;1Hnew",out)
        s.seek(0);s.truncate(0);screen.draw(["one","new"],80,25);self.assertEqual(s.getvalue(),"")
        screen.draw(["one"],80,25);self.assertIn("\x1b[2;1H\x1b[K",s.getvalue())
    def test_pagination(self):
        h=["header"];c=[[str(i) for i in range(20)]];f=[]
        a=m.viewport(h,c,f,6,1,0,8);b=m.viewport(h,c,f,6,2,0,8)
        self.assertLessEqual(len(a),6);self.assertLessEqual(len(b),6);self.assertNotEqual(a,b)
    def test_narrow_terminal_never_hides_jobs(self):
        head=["ACP supervisor active with long header","Host resources and worker counts"]
        cards=[["UNIQUE_JOB_MARKER","Progress 50%","ETA 60s"]]
        foot=["RECENT_END"]
        for width,height in ((20,4),(12,3),(5,2),(40,1)):
            frames=[m.viewport(head,cards,foot,height,p,0,8,width) for p in range(1,100)]
            self.assertTrue(all(len(f)<=height for f in frames))
            self.assertTrue(all(len(line)<=width-1 for f in frames for line in f))
            # The marker may be wrapped; every non-whitespace character must
            # survive pagination in at least one page sequence.
            combined="".join("".join(f[1:] if height>1 else f).replace(" ","") for f in frames)
            self.assertIn("UNIQUE_JOB_MARKER",combined)
            self.assertIn("RECENT_END",combined)
    def test_critical_dependency_and_workspace(self):
        nodes=[{"id":"a","workspace":"w"},{"id":"b","workspace":"w"},{"id":"c","workspace":"z"}]
        self.assertEqual(m.critical(nodes,{"a":2,"b":4,"c":7},[("c","a")],False),9)
        self.assertIsNone(m.critical(nodes,{"a":None,"b":4,"c":7},[],False))
        self.assertIsNone(m.critical(nodes,{"a":2,"b":4,"c":7},[],True))
    def test_stale_rate_is_unknown(self):
        self.assertIsNone(m.observed_rate([1,2,3,4],1000,10))
    def native_event(self,role,item,session="s"):
        return {"type":role,"session_id":session,"message":{"content":[item]}}
    def test_live_native_counts(self):
        reader=m.NativeActivity("s")
        start=lambda i,name:self.native_event("assistant",{"type":"tool_use","id":i,"name":name,"input":{"command":"secret not displayed"}})
        end=lambda i,error:self.native_event("user",{"type":"tool_result","tool_use_id":i,"is_error":error})
        reader.event(start("1","shell"));reader.event(start("2","run_code"));reader.event(start("3","write_file"))
        reader.event(start("1","shell"));reader.event(end("1",False));reader.event(end("1",False));reader.event(end("2",True))
        reader.event(self.native_event("assistant",{"type":"tool_use","id":"wrong","name":"shell"},"other"))
        result=reader.summary()
        self.assertEqual((result["issued"],result["ok"],result["errors"],result["pending"]),(3,1,1,1))
        self.assertNotIn("secret",str(result))
    def test_native_incremental_partial_line(self):
        reader=m.NativeActivity("s")
        f=Path(self.tmp.name)/"stdout"
        first=self.native_event("assistant",{"type":"tool_use","id":"1","name":"shell"})
        second=self.native_event("user",{"type":"tool_result","tool_use_id":"1","is_error":False})
        f.write_bytes((json.dumps(first)+"\n"+json.dumps(second)).encode())
        reader.consume(f);self.assertEqual(reader.summary()["pending"],1);self.assertTrue(reader.summary()["partial"])
        with f.open("ab") as out:out.write(b"\n")
        reader.consume(f);self.assertEqual(reader.summary()["completed"],1);self.assertFalse(reader.summary()["partial"])
        reader.consume(f);self.assertEqual(reader.summary()["completed"],1)
    def test_no_fabricated_functional_percentage(self):
        self.job("a","RUNNING",started=self.now-10)
        j=self.snap()
        cli=dict(issued=11,completed=9,ok=7,errors=2,pending=2,last=self.now-5,last_tool="shell",events=20,partial=False)
        with patch.object(m,"native_stream",return_value=(cli,None)):
            _,cards,_=m.render(j,{"workers":2},self.now,{})
        text="\n".join(cards[0])
        self.assertIn("Progreso estimado:",text);self.assertIn("heuristica temporal 300s; confianza muy baja",text)
        self.assertIn("81.8% finalizadas (9/11)",text);self.assertIn("errores 2",text)
        self.assertIn("no es porcentaje global",text)
    def test_numeric_display_progress_sources_and_bounds(self):
        queued={"status":"QUEUED","units":{},"created":self.now-10}
        self.assertEqual(m.display_progress(queued,self.now),(0.0,"queued",0,0))
        declared={"status":"RUNNING","units":{"completed":120,"total":100},"started":self.now-20}
        self.assertEqual(m.display_progress(declared,self.now),(99.0,"declared units",120,100))
        hist={"status":"RUNNING","units":{},"started":self.now-100,"eta":(100,50,150,5)}
        self.assertEqual(m.display_progress(hist,self.now),(50.0,"ETA historico; confianza baja",None,None))
        hist["eta"]=(0,0,0,5)
        self.assertEqual(m.display_progress(hist,self.now)[0],95.0)
        heuristic={"status":"RUNNING","units":{},"started":self.now-300,"eta":None}
        self.assertEqual(m.display_progress(heuristic,self.now)[0:2],(50.0,"heuristica temporal 300s; confianza muy baja"))
        heuristic["started"]=self.now-10000
        self.assertEqual(m.display_progress(heuristic,self.now)[0],90.0)
    def test_render_numeric_queue_and_units(self):
        self.job("q","QUEUED")
        self.job("r","RUNNING",started=self.now-10)
        s=self.snap()
        for j in s["selected"]:
            if j["id"]=="r":
                j["units"]={"completed":10,"total":10,"unit":"tasks","phase":"done","advanced":self.now,"samples":"[]"}
        _,cards,_=m.render(s,{"workers":2},self.now,{})
        txt="\n".join(x for card in cards for x in card)
        self.assertIn("0.0% | en cola",txt)
        self.assertIn("99.0% | 10/10",txt)
        self.assertNotIn("100.0% | 10/10",txt)
    def test_activity_matches_process_identity(self):
        old={"members":{(1,1):(1,100,100),(2,2):(2,200,200)}}
        new={"members":{(2,2):(3,210,210),(1,1):(2,110,110)}}
        self.assertEqual(m.activity(old,new,1),(2,20,20))
        self.assertIsNone(m.activity(old,{"members":{(3,3):(2,10,10)}},1))
if __name__=="__main__":unittest.main()
