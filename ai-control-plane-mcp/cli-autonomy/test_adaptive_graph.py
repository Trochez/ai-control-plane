import unittest
from adaptive_graph import Graph, Node, duration_estimate, checkpoint_estimate

class GraphTests(unittest.TestCase):
    def test_invalid_graphs(self):
        for nodes in (
            [Node("a"),Node("a")],
            [Node("a",("missing",))],
            [Node("a",("b",)),Node("b",("a",))],
            [Node("a"),Node("b",("c",)),Node("c",("b",))],
        ):
            with self.subTest(nodes=nodes),self.assertRaises(ValueError):Graph(nodes)
        with self.assertRaises(ValueError):Node("a",("a",))
    def test_dag_ready_and_failure_propagation(self):
        g=Graph([Node("a"),Node("b"),Node("c",("a",)),Node("d",("c","b"))])
        s={k:"QUEUED" for k in g.nodes}
        self.assertEqual(set(g.ranked_ready(s,{},100)),{"a","b"})
        s["a"]="SUCCEEDED"
        self.assertEqual(set(g.ranked_ready(s,{},100)),{"b","c"})
        s["a"]="FAILED"
        r=g.readiness(s)
        self.assertEqual(r["c"][0],"dependency_failed")
        self.assertEqual(r["d"][0],"dependency_failed")
        self.assertEqual(g.ranked_ready(s,{},100),["b"])
    def test_unknown_dependency_never_success(self):
        g=Graph([Node("a"),Node("b",("a",))])
        self.assertEqual(g.readiness({"b":"QUEUED"})["b"],("waiting_dependencies",("a",)))
    def test_critical_path(self):
        g=Graph([Node("a"),Node("b"),Node("c",("a",)),Node("d",("b","c"))])
        values,paths=g.critical_remaining({"a":3,"b":4,"c":8,"d":2})
        self.assertEqual(values["a"],13)
        self.assertEqual(paths["a"],("a","c","d"))
        self.assertEqual(g.ranked_ready({"a":"QUEUED","b":"QUEUED","c":"QUEUED","d":"QUEUED"},{"a":3,"b":4,"c":8,"d":2},0),["a","b"])
        values,_=g.critical_remaining({"a":3,"b":4,"c":None,"d":2})
        self.assertIsNone(values["a"])
        self.assertEqual(values["b"],6)
    def test_starvation(self):
        g=Graph([Node("old",priority=-100,created=0),Node("new",priority=100,created=999)])
        self.assertEqual(g.ranked_ready({"old":"QUEUED","new":"QUEUED"},{},1000),["old","new"])
    def test_large_graph_iterative(self):
        g=Graph([Node(str(i),(str(i-1),) if i else ()) for i in range(2000)])
        durations={str(i):1 for i in range(2000)}
        vals,_=g.critical_remaining(durations)
        self.assertEqual(vals["0"],2000)
    def test_duration_estimate(self):
        self.assertIsNone(duration_estimate([10,20]))
        e=duration_estimate([10,20,30,40,50])
        self.assertEqual(e.central,30)
        self.assertLess(e.low,e.central)
        self.assertGreater(e.high,e.central)
        self.assertEqual(e.confidence,"low")
    def test_checkpoint_estimate(self):
        self.assertIsNone(checkpoint_estimate([(0,0),(5,0),(10,0)],100))
        e=checkpoint_estimate([(0,0),(10,10),(20,20),(30,30)],100)
        self.assertEqual(e.central,70)
        self.assertEqual(checkpoint_estimate([(0,0),(10,100)],100).central,0)
        with self.assertRaises(ValueError):checkpoint_estimate([(0,1),(1,0)],100)
    def test_checkpoint_gap(self):
        e=checkpoint_estimate([(0,0),(10,0),(20,10),(30,20),(40,30)],100)
        self.assertGreater(e.high,70)
        self.assertEqual(e.central,70)
    def test_reject_bad_duration(self):
        with self.assertRaises(ValueError):duration_estimate([1,float("nan")])
        with self.assertRaises(ValueError):Graph([Node("a")]).critical_remaining({"a":-1})
