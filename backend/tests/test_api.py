import os,sys,pathlib, tempfile, unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
os.environ.setdefault("CHAOSLAB_DB",str(pathlib.Path(tempfile.gettempdir())/"chaoslab-test.sqlite3"))
from fastapi.testclient import TestClient
from app.api.main import app
from app.scenarios.catalog import template,scenario
from app.simulation.engine import Engine

class ApiTests(unittest.TestCase):
    def test_lifecycle_reports(self):
        with TestClient(app) as client:
            c=template("A")
            r=client.post("/api/experiments",json={"config":c}).json()
            id=r["id"]
            url="/api/experiments/"+id
            self.assertEqual(client.post(url+"/actions/start",json={}).status_code,200)
            self.assertEqual(client.post(url+"/actions/pause",json={}).status_code,200)
            self.assertEqual(client.post(url+"/actions/inject-failure",json={"target":"web","failure":"crash"}).status_code,200)
            with client.websocket_connect("/ws/experiments/"+id) as ws:
                self.assertEqual(ws.receive_json()["status"],"PAUSED")
            self.assertEqual(client.post(url+"/actions/step",json={}).status_code,200)
            self.assertEqual(client.post(url+"/actions/stop",json={}).status_code,200)
            for fmt in ("pdf","csv","json"):
                res=client.get(url+"/report/"+fmt)
                self.assertEqual(res.status_code,200)
                self.assertTrue(res.content.startswith(b"%PDF") if fmt=="pdf" else len(res.content)>0)
            self.assertEqual(client.delete(url).status_code,200)
    def test_scenarios(self):
        for i in range(8):
            e=Engine(scenario(i)); m=e.finish()
            self.assertEqual(m["generated"],sum(m[k] for k in ("successful","degraded","failed","cancelled","pending")))
            print("Scenario",i,"requests",m["generated"],"availability",m["availability"])
    def test_projects(self):
        with TestClient(app) as c:
            r=c.post("/api/projects",json={"name":"test","config":template()})
            self.assertEqual(r.status_code,200)
            id=r.json()["id"]
            self.assertEqual(c.get("/api/projects/"+id).status_code,200)
            self.assertEqual(c.delete("/api/projects/"+id).status_code,200)

