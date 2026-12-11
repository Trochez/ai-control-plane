import unittest
from dataclasses import replace
from recovery_policy import *

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.i=detect("incident-1","https://example.invalid/chat/a",100,"PREPARING")
        self.c=confirm(self.i,self.i.incident_id,110)
        self.o=Observation(self.i.incident_id,self.i.origin,111,True,False,True,True)
        self.g=NativeGate(False,True,True)
    def check(self, reason, incident=None, observation=None, gate=None, now=112, delivery="PREPARING"):
        result,actual=validate(incident or self.c,observation or self.o,gate or self.g,now,delivery)
        self.assertEqual(actual,reason)
        return result
    def test_pause(self): self.assertEqual(self.i.phase,Phase.PAUSED)
    def test_confirmation_required(self): self.check("CONFIRMATION_REQUIRED",incident=self.i)
    def test_stale_confirmation(self):
        with self.assertRaises(ValueError): confirm(self.i,"other",110)
    def test_predates_incident(self):
        with self.assertRaises(ValueError): confirm(self.i,self.i.incident_id,99)
    def test_hold(self): self.check("NATIVE_HOLD",gate=replace(self.g,hold_active=True))
    def test_disabled(self): self.check("NATIVE_DISABLED",gate=replace(self.g,delivery_enabled=False))
    def test_policy(self): self.check("NATIVE_POLICY",gate=replace(self.g,policy_allowed=False))
    def test_wrong_origin(self): self.check("OBSERVATION_MISMATCH",observation=replace(self.o,origin="other"))
    def test_wrong_incident(self): self.check("OBSERVATION_MISMATCH",observation=replace(self.o,incident_id="other"))
    def test_stale_observation(self): self.check("STALE_OBSERVATION",now=142)
    def test_future_observation(self): self.check("STALE_OBSERVATION",now=110)
    def test_challenge_returns_to_pause(self):
        r=self.check("CHALLENGE_PRESENT",observation=replace(self.o,challenge=True))
        self.assertEqual(r.phase,Phase.PAUSED); self.assertIsNone(r.confirmed_at)
    def test_chat_not_ready(self):
        for k in ("visible","ready","draft_empty"):
            self.check("CHAT_NOT_READY",observation=replace(self.o,**{k:False}))
    def test_no_replay(self):
        for s in ("SEND_FENCED","SEND_UNCERTAIN","SEND_ATTEMPTED","BLOCKED_AFTER_FENCE","UNKNOWN"):
            self.assertEqual(self.check("NO_REPLAY",delivery=s).phase,Phase.REVIEW_REQUIRED)
            self.assertEqual(detect("new",self.i.origin,120,s).phase,Phase.REVIEW_REQUIRED)
    def test_new_incident(self):
        i=detect("incident-2",self.i.origin,120,"PREPARING")
        self.assertEqual(i.phase,Phase.PAUSED)
        with self.assertRaises(ValueError): confirm(i,self.i.incident_id,121)
    def test_validated_is_not_authorization(self):
        r=self.check("VALIDATED_NOT_AUTHORIZATION")
        self.assertEqual(r.phase,Phase.RECOVERY_VALIDATED)
        self.check("NATIVE_HOLD",incident=r,gate=replace(self.g,hold_active=True))
if __name__=="__main__": unittest.main()
