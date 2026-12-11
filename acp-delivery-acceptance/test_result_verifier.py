import hashlib,json,unittest,copy
from result_verifier import verify_pages
class Tests(unittest.TestCase):
    def setUp(self):
        self.b="fixture";self.e="evt_"+hashlib.sha256(("acp-batch-v1:"+self.b).encode()).hexdigest()
        self.rows=[{"id":"a","status":"SUCCEEDED","code":0,"answer":"\u00e1\u2603"*50},{"id":"b","status":"SUCCEEDED","code":0}]
        self.build()
    def build(self):
        raw=[json.dumps(x,ensure_ascii=False,separators=(",",":"),sort_keys=True) for x in self.rows]
        self.d=hashlib.sha256(("["+",".join(raw)+"]").encode()).hexdigest();self.pages={}
        for i,s in enumerate(raw):
            for o in range(0,len(s),17):
                f=s[o:o+17];end=o+len(f)
                n={"index":i,"offset":end} if end<len(s) else {"index":i+1,"offset":0} if i+1<len(raw) else None
                self.pages[i,o]={"batch_id":self.b,"event_id":self.e,"result_digest":self.d,"total":len(raw),"index":i,"offset":o,"result_json_fragment":f,"next":n}
    def runcheck(self):
        return verify_pages(lambda b,c:copy.deepcopy(self.pages[c["index"],c["offset"]]),self.b,self.e,self.d)
    def test_unicode_fragments(self):self.assertEqual(self.runcheck()["results"],self.rows)
    def test_failure_terminal(self):
        self.rows[1].update(status="FAILED",code=1);self.build();self.assertFalse(self.runcheck()["all_succeeded"])
    def test_nonterminal(self):
        self.rows[1]["status"]="RUNNING";self.build()
        with self.assertRaises(ValueError):self.runcheck()
    def test_duplicate(self):
        self.rows[1]["id"]="a";self.build()
        with self.assertRaises(ValueError):self.runcheck()
    def test_tamper(self):
        self.pages[0,0]["result_json_fragment"]="X"+self.pages[0,0]["result_json_fragment"][1:]
        with self.assertRaises(ValueError):self.runcheck()
    def test_wrong_event(self):
        self.pages[0,0]["event_id"]="wrong"
        with self.assertRaises(ValueError):self.runcheck()
    def test_cursor_loop(self):
        self.pages[0,0]["next"]={"index":0,"offset":0}
        with self.assertRaises(ValueError):self.runcheck()
    def test_truncated(self):
        self.pages[0,0]["next"]=None
        with self.assertRaises(ValueError):self.runcheck()
    def test_total_change(self):
        self.pages[0,17]["total"]=3
        with self.assertRaises(ValueError):self.runcheck()
if __name__=="__main__":unittest.main()
