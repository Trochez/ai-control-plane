import unittest
from policy import INIT_ERROR,read_with_retry,reconcile_write

class PolicyTests(unittest.TestCase):
    def invoke(self, outcomes, name="agent_info"):
        calls=[]; waits=[]; audit=[]; seq=iter(outcomes)
        def call(tool,args):
            calls.append(tool);v=next(seq)
            if isinstance(v,Exception):raise v
            return v
        try:return read_with_retry(call,name,{},sleep=waits.append,audit=audit.append),calls,waits,audit
        except Exception as e:return e,calls,waits,audit
    def test_success(self):
        v,c,w,a=self.invoke([42]);self.assertEqual((v,len(c),w),(42,1,[]))
    def test_recover(self):
        v,c,w,a=self.invoke([RuntimeError(INIT_ERROR),42]);self.assertEqual((v,len(c),w),(42,2,[.5]))
    def test_bounded(self):
        v,c,w,a=self.invoke([RuntimeError(INIT_ERROR)]*3);self.assertIsInstance(v,RuntimeError);self.assertEqual((len(c),w),(3,[.5,1.5]))
    def test_security_never_retried(self):
        for reason in ("safety","permission","approval","policy","429","human verification"):
            v,c,w,a=self.invoke([RuntimeError(reason+" "+INIT_ERROR),42]);self.assertEqual((len(c),w),(1,[]))
    def test_unknown_error(self):
        v,c,w,a=self.invoke([RuntimeError("unexpected"),42]);self.assertEqual(len(c),1)
    def test_write_rejected(self):
        for name in ("agent_submit","batch_submit","batch_ack","execute_action","write_file","batch_watch"):
            v,c,w,a=self.invoke([42],name);self.assertIsInstance(v,ValueError);self.assertEqual(c,[])
    def test_existing(self):
        r=reconcile_write(key="k",fingerprint="f",authoritative_record={"key":"k","fingerprint":"f","id":"j"});self.assertEqual((r.decision,r.existing_id),("RECOVER_EXISTING","j"))
    def test_missing(self):
        self.assertEqual(reconcile_write(key="k",fingerprint="f",authoritative_record=None).decision,"UNKNOWN_STOP")
    def test_conflict(self):
        self.assertEqual(reconcile_write(key="k",fingerprint="f",authoritative_record={"key":"k","fingerprint":"other","id":"j"}).decision,"CONFLICT_STOP")
    def test_missing_id(self):
        self.assertEqual(reconcile_write(key="k",fingerprint="f",authoritative_record={"key":"k","fingerprint":"f"}).decision,"UNKNOWN_STOP")
    def test_missing_key(self):
        with self.assertRaises(ValueError):reconcile_write(key="",fingerprint="f",authoritative_record=None)

if __name__=="__main__":unittest.main()
