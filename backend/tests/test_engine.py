import unittest,sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from app.simulation.engine import Engine,validate
from app.scenarios.catalog import template,scenario

def single(duration=120,rate=100):
    return dict(nodes=[dict(id="s",kind="app",cores=1,concurrency=100000,queue=100000,service_ms=10)],
      edges=[],types=[dict(id="read",path=["s"])],duration=duration,seed=42,deadline_s=100,
      traffic=dict(rate=rate,arrival="fixed"))

class EngineTests(unittest.TestCase):
    def test_queue_theory(self):
        c=single(1000,50); c["traffic"]["arrival"]="poisson"
        m=Engine(c).finish()
        print("M/M/1",round(m["utilization"]["s"],4),round(m["mean_ms"],3))
        self.assertLess(abs(m["utilization"]["s"]-.5),.025)
        self.assertLess(abs(m["mean_ms"]-20),1)
    def test_outage(self):
        c=single(); c["failures"]=[dict(time=40,target="s",failure="crash",duration=30)]
        m=Engine(c).finish()
        print("Outage",m["downtime"],m["availability"])
        self.assertAlmostEqual(m["downtime"],30,delta=2)
        self.assertAlmostEqual(m["availability"],75,delta=2)
    def test_determinism_accounting(self):
        c=scenario(0)
        a=Engine(c).finish(); b=Engine(c).finish()
        self.assertEqual(a,b)
        self.assertEqual(a["generated"],sum(a[k] for k in ("successful","degraded","failed","cancelled","pending")))
    def test_validation(self):
        c=template(); c["edges"]=[]
        with self.assertRaises(ValueError): validate(c)
if __name__=="__main__": unittest.main()

