import unittest
from adaptive_resources import *
class ResourceTests(unittest.TestCase):
    def test_more_than_four(self):
        s=Snapshot(16,10,32*GIB,20*GIB,100*GIB)
        n,_=additional_capacity(Policy(),s,PROFILES["llm"])
        self.assertGreater(n,4)
    def test_ram_pressure(self):
        self.assertEqual(additional_capacity(Policy(),Snapshot(16,10,32*GIB,3*GIB,100*GIB),PROFILES["llm"])[0],0)
    def test_cpu_pressure(self):
        self.assertEqual(additional_capacity(Policy(),Snapshot(16,90,32*GIB,20*GIB,100*GIB),PROFILES["llm"])[0],0)
    def test_gpu_unknown(self):
        self.assertEqual(additional_capacity(Policy(),Snapshot(16,10,32*GIB,20*GIB,100*GIB),PROFILES["gpu"]),(0,"gpu_metrics_unavailable"))
    def test_gpu_and_provider(self):
        s=Snapshot(16,10,32*GIB,20*GIB,100*GIB,5*GIB)
        self.assertEqual(additional_capacity(Policy(provider_slots=1),s,PROFILES["gpu"])[0],1)
    def test_reservations(self):
        s=Snapshot(16,10,32*GIB,20*GIB,100*GIB)
        self.assertEqual(additional_capacity(Policy(),s,PROFILES["llm"],reserved={"ram":30*GIB})[0],0)
    def test_unknown_metrics(self):
        self.assertEqual(additional_capacity(Policy(),None,PROFILES["llm"])[0],0)
    def test_hysteresis(self):
        t=[0]; sc=Scale(Policy(),lambda:t[0])
        self.assertEqual(sc.update(2,8,8),10)
        t[0]=1;self.assertEqual(sc.update(2,20,20),10)
        t[0]=11;self.assertEqual(sc.update(2,20,20),22)
        t[0]=12;self.assertEqual(sc.update(1,0,20),22)
        t[0]=133;self.assertEqual(sc.update(1,0,20),2)
        self.assertGreaterEqual(sc.update(8,0,0),8)
if __name__=="__main__":unittest.main()
