import asyncio,threading,time,uuid,statistics
from pathlib import Path
from fastapi import FastAPI,HTTPException,WebSocket,WebSocketDisconnect
from fastapi.responses import Response,FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field
from app.simulation.engine import Engine,validate,FAILURES,KINDS
from app.scenarios.catalog import template,scenario,SCENARIOS
from app.database import store
from app.analytics.analysis import analyze
from app.reports.export import export

app=FastAPI(title="ChaosLab",version="1.0")
app.add_middleware(CORSMiddleware,allow_origins=["http://127.0.0.1:5173","http://localhost:5173"],allow_methods=["*"],allow_headers=["*"])
runs={}
class ConfigBody(BaseModel):
    name: str="Untitled"
    config: dict
class Action(BaseModel):
    target: str|None=None
    targets: list[str]|None=None
    failure: str|None=None
    value: float=1
    duration: float|None=None
    speed: float=1
    traffic: dict|None=None

def error(msg,code=400):
    raise HTTPException(code,detail={"message":str(msg)})
def checked(c):
    try: validate(c)
    except (ValueError,KeyError,TypeError) as e: error(e)
    return c
def lookup(id):
    if id not in runs: error("Run not active",404)
    return runs[id]
class Run:
    def __init__(self,config,id=None):
        self.id=id or str(uuid.uuid4()); self.config=config
        self.engine=Engine(config); self.state="CREATED"; self.speed=1
        self.lock=threading.RLock(); self.thread=None; self.actions=[]; self.samples=[]; self.seq=0
    def save(self):
        m=self.engine.metrics()
        data=dict(config=self.config,state=self.state,metrics=m,events=self.engine.events[-5000:],
          actions=self.actions,samples=self.samples,analysis=analyze(self.config,m,self.engine.events))
        store.save("runs",data,self.id)
    def snapshot(self):
        with self.lock:
            return dict(id=self.id,status=self.state,seq=self.seq,speed=self.speed,**self.engine.snapshot())
    def worker(self):
        try:
            while True:
                with self.lock:
                    if self.state in ("STOPPED","COMPLETED","FAILED"): return
                    if self.state=="RUNNING":
                        t=min(self.engine.duration,self.engine.env.now+.25*self.speed)
                        self.engine.advance(t); self.seq+=1
                        self.samples.append(self.engine.metrics())
                        self.samples=self.samples[-500:]
                        if t>=self.engine.duration:
                            self.engine.finish(); self.state="COMPLETED"; self.save(); return
                time.sleep(.25)
        except Exception as e:
            with self.lock:
                self.state="FAILED"; self.engine._event("error",str(e)); self.save()
    def start(self):
        self.state="RUNNING"
        if not self.thread or not self.thread.is_alive():
            self.thread=threading.Thread(target=self.worker,daemon=True); self.thread.start()
    def command(self,kind,a):
        with self.lock:
            if kind=="start" and self.state=="CREATED": self.start()
            elif kind=="pause" and self.state=="RUNNING": self.state="PAUSED"
            elif kind=="resume" and self.state=="PAUSED": self.start()
            elif kind=="stop" and self.state in ("RUNNING","PAUSED","CREATED"):
                self.state="STOPPED"; self.save()
            elif kind=="step" and self.state=="PAUSED":
                self.engine.advance(min(self.engine.duration,self.engine.env.now+.25)); self.seq+=1
                if self.engine.env.now>=self.engine.duration:
                    self.engine.finish(); self.state="COMPLETED"; self.save()
            elif kind=="speed" and .1<=a.speed<=100: self.speed=a.speed
            elif kind in ("inject-failure","recover","traffic") and self.state in ("RUNNING","PAUSED"):
                c=a.model_dump(exclude_none=True)
                c["action"]={"inject-failure":"inject","recover":"recover","traffic":"traffic"}[kind]
                if kind!="traffic":
                    targets=c.get("targets") or [c.get("target")]
                    valid=set(self.engine.nodes)|{f"{a}->{b}" for a,b in self.engine.edges}
                    if not set(targets)<=valid: error("Unknown target")
                if kind=="inject-failure" and c.get("failure","crash") not in FAILURES: error("Unknown failure")
                if kind=="traffic" and (not c.get("traffic") or c["traffic"].get("rate",1)<=0): error("Invalid traffic")
                c["time"]=self.engine.env.now
                self.actions.append(c); self.engine.command(c)
            else: error(f"Invalid transition {self.state} → {kind}")
            return self.snapshot()
@app.get("/api/health")
def health(): return {"status":"ok"}
@app.get("/api/catalog")
def catalog(): return dict(templates={k:template(k) for k in "ABCDE"},scenarios=[dict(name=n,config=scenario(i)) for i,n in enumerate(SCENARIOS)],kinds=KINDS,failures=FAILURES)
@app.post("/api/validate")
def validate_api(body:ConfigBody): checked(body.config); return {"valid":True}
@app.post("/api/projects")
def project_create(body:ConfigBody):
    checked(body.config); id=store.save("projects",body.model_dump()); return store.get("projects",id)
@app.get("/api/projects")
def projects(): return store.listing("projects")
@app.get("/api/projects/{id}")
def project_get(id:str):
    try: return store.get("projects",id)
    except KeyError: error("Not found",404)
@app.put("/api/projects/{id}")
def project_update(id:str,body:ConfigBody):
    project_get(id); checked(body.config); store.save("projects",body.model_dump(),id); return store.get("projects",id)
@app.delete("/api/projects/{id}")
def project_delete(id:str):
    try: store.remove("projects",id)
    except KeyError: error("Not found",404)
    return {"deleted":True}
@app.post("/api/experiments")
def create(body:ConfigBody):
    r=Run(checked(body.config)); runs[r.id]=r; return r.snapshot()
@app.get("/api/experiments")
def history(): return store.listing("runs")
@app.get("/api/experiments/{id}")
def get_run(id:str):
    if id in runs: return runs[id].snapshot()
    try: return store.get("runs",id)
    except KeyError: error("Not found",404)
@app.delete("/api/experiments/{id}")
def delete_run(id:str):
    if id in runs:
        r=runs[id]
        if r.state in ("RUNNING","PAUSED","CREATED"): r.command("stop",Action())
        if r.thread: r.thread.join(timeout=2)
        del runs[id]
    try: store.remove("runs",id)
    except KeyError: error("Not found",404)
    return {"deleted":True}
@app.post("/api/experiments/{id}/actions/{kind}")
def action(id:str,kind:str,body:Action):
    if kind=="reset": return create(ConfigBody(config=lookup(id).config))
    if kind=="replay":
        old=store.get("runs",id) if id not in runs else dict(config=runs[id].config,actions=runs[id].actions)
        r=Run(old["config"])
        for c in old.get("actions",[]): r.engine.env.process(r.engine._scheduled(c))
        runs[r.id]=r; return r.snapshot()
    return lookup(id).command(kind,body)
@app.get("/api/experiments/{id}/result")
def result(id:str):
    try: return store.get("runs",id)
    except KeyError: error("Completed or stopped run required",404)
@app.get("/api/experiments/{id}/report/{fmt}")
def report(id:str,fmt:str):
    data=result(id)
    try: content,mime=export(data,fmt)
    except ValueError as e: error(e)
    return Response(content,media_type=mime,headers={"Content-Disposition":f'attachment; filename="chaoslab-{id}.{fmt}"'})
@app.post("/api/batch")
def batch(body:dict):
    c=checked(body.get("config",{})); count=max(1,min(30,int(body.get("repetitions",3))))
    rows=[]
    for i in range(count):
        cfg={**c,"seed":int(c.get("seed",1))+i}; e=Engine(cfg); m=e.finish()
        id=store.save("runs",dict(config=cfg,state="COMPLETED",metrics=m,events=e.events,actions=[],samples=[],analysis=analyze(cfg,m,e.events)))
        rows.append(dict(id=id,seed=cfg["seed"],metrics=m))
    summary={}
    for k in ("availability","downtime","success_rate","p95_ms","throughput"):
        vals=[r["metrics"][k] for r in rows if r["metrics"][k] is not None]
        summary[k]=dict(mean=statistics.mean(vals),std=statistics.pstdev(vals)) if vals else None
    return dict(runs=rows,summary=summary)
@app.post("/api/compare")
def compare(body:dict):
    try: rows=[store.get("runs",id) for id in body["ids"]]
    except (KeyError,TypeError): error("Valid saved run IDs required")
    if len(rows)<2: error("Select at least two runs")
    base=rows[0]["metrics"]["downtime"]
    data=dict(runs=[dict(id=r["id"],config=r["config"],metrics=r["metrics"],improvement=(base-r["metrics"]["downtime"])/base*100 if base else None) for r in rows])
    id=store.save("comparisons",data); return dict(id=id,**data)
@app.websocket("/ws/experiments/{id}")
async def socket(ws:WebSocket,id:str):
    await ws.accept()
    if id not in runs: await ws.close(code=1008); return
    try:
        while True:
            await ws.send_json(runs[id].snapshot())
            try:
                message=await asyncio.wait_for(ws.receive(),timeout=.25)
                if message["type"]=="websocket.disconnect": return
            except asyncio.TimeoutError:
                pass
    except (WebSocketDisconnect,RuntimeError,KeyError): pass

dist=Path(__file__).resolve().parents[3]/"frontend"/"dist"
if dist.exists():
    app.mount("/",StaticFiles(directory=dist,html=True),name="ui")

