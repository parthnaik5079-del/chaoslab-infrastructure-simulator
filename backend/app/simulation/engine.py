"""Deterministic discrete-event infrastructure model. No wall clock or I/O."""
import math
import random
import statistics
from collections import Counter, defaultdict
try:
    import simpy
except ImportError:
    from . import des as simpy

KINDS = ("client","web","app","gateway","balancer","primary","replica","cache","auth","payment","notification","queue","router","backup","service")
FAILURES = ("crash","database","latency","loss","cpu","memory","cache","balancer","service","cascade","spike","partition")

def validate(config):
    nodes = config.get("nodes", [])
    ids = [n["id"] for n in nodes]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("Node IDs must be unique and nonempty")
    if any(n.get("kind","app") not in KINDS for n in nodes):
        raise ValueError("Unknown component type")
    for n in nodes:
        for key in ("cores","concurrency","memory_mb"):
            if n.get(key, {"cores":4,"concurrency":200,"memory_mb":2048}[key]) <= 0:
                raise ValueError(f"{n['id']}: {key} must be positive")
        if n.get("queue",100) < 0 or n.get("service_ms",20) <= 0:
            raise ValueError("Invalid queue or service time")
    edges = config.get("edges", [])
    pairs = set()
    for e in edges:
        pair = (e["source"],e["target"])
        if not set(pair) <= set(ids) or pair in pairs or pair[0] == pair[1]:
            raise ValueError("Invalid or duplicate connection")
        pairs.add(pair)
        if e.get("latency_ms",2) < 0 or not 0 <= e.get("loss",0) <= 1 or e.get("bandwidth_mbps",1000) <= 0:
            raise ValueError("Invalid connection settings")
    types = config.get("types", [])
    if not types:
        raise ValueError("At least one request type is required")
    for t in types:
        path = t["path"]
        if not path or not set(path) <= set(ids):
            raise ValueError("Unknown node in request path")
        for a,b in zip(path,path[1:]):
            if (a,b) not in pairs:
                raise ValueError(f"Missing connection {a} to {b}")
    traffic = config.get("traffic",{})
    if traffic.get("mode","open") not in ("open","closed") or traffic.get("rate",10) <= 0:
        raise ValueError("Invalid traffic mode or rate")
    if config.get("duration",60) <= 0 or config.get("duration",60) > 3600:
        raise ValueError("Duration must be between 0 and 3600 seconds")
    return config

def percentile(values, p):
    if not values: return None
    a = sorted(values)
    return a[max(0,math.ceil(p*len(a))-1)]

class Engine:
    def __init__(self, config, commands=()):
        self.config = validate(config)
        self.env = simpy.Environment()
        self.duration = float(config.get("duration",60))
        seed = int(config.get("seed",1))
        self.rng = {k:random.Random(f"{seed}:{k}") for k in ("arrivals","types","service","loss","jitter")}
        self.nodes = {}
        for spec in config["nodes"]:
            n = dict(spec)
            n.update(cpu=simpy.Resource(self.env,capacity=int(n.get("cores",4))),
                     slots=simpy.Resource(self.env,capacity=int(n.get("concurrency",200))),
                     state="healthy", held=0, busy=0, cpu_time=0., last=0., peak_queue=0,
                     faults={}, breaker="closed", history=[], opened=0., probes=0,
                     healthy=True, checks=[0,0], replicas=1, scaled=0., cache_hits=0, lookups=0)
            self.nodes[n["id"]] = n
        self.edges = {(e["source"],e["target"]):e for e in config.get("edges",[])}
        self.traffic = dict(config.get("traffic",{}))
        self.events, self.requests, self.commands = [], [], []
        self.counter = 0
        self.lb = Counter()
        self.primary = next((k for k,n in self.nodes.items() if n.get("kind")=="primary"),None)
        self.promoted = None
        self.backup_time = 0.
        self.writes = 0
        self._event("run","started")
        self.env.process(self._arrivals())
        self.env.process(self._maintenance())
        for c in list(config.get("failures",[])) + list(commands):
            self.env.process(self._scheduled(dict(c)))

    def _event(self, kind, message, target=None, **extra):
        self.events.append(dict(time=round(self.env.now,6),kind=kind,message=message,target=target,**extra))

    def _touch(self,n):
        n["cpu_time"] += (self.env.now-n["last"])*n["busy"]
        n["last"] = self.env.now

    def _scheduled(self,c):
        at = max(0,float(c.get("time",0)))
        if at > self.env.now: yield self.env.timeout(at-self.env.now)
        repeats = max(1,min(100,int(c.get("repeat",1))))
        for i in range(repeats):
            if self.env.now >= self.duration: return
            self.command(c,record=True)
            if i+1 < repeats: yield self.env.timeout(max(.001,float(c.get("interval",1))))

    def command(self,c,record=True):
        c = dict(c)
        c["time"] = self.env.now
        if record: self.commands.append(c)
        action = c.get("action","inject")
        targets = c.get("targets") or [c.get("target")]
        if action == "traffic":
            self.traffic.update(c.get("traffic",{}))
            self._event("traffic","Traffic changed")
            return
        for target in targets:
            if target not in self.nodes and target not in [f"{a}->{b}" for a,b in self.edges]:
                continue
            if action == "recover":
                self._clear(target,c.get("failure"))
                continue
            failure = c.get("failure","crash")
            if failure not in FAILURES: raise ValueError("Unknown failure")
            n = self.nodes.get(target)
            if n: n["faults"][failure] = float(c.get("value",1))
            else:
                self._event("failure",failure,target)
                self.link_faults = getattr(self,"link_faults",{})
                self.link_faults[target] = (failure,float(c.get("value",1)))
            if n:
                if failure in ("crash","database","cache","balancer","service","partition"):
                    n["state"] = "failed"
                self._event("failure",failure,target)
                recovery = self.config.get("recovery",{})
                if recovery.get("restart") and failure in ("crash","database","cache","balancer","service"):
                    self.env.process(self._clear_later(target,failure,float(recovery.get("restart_s",10))))
            if c.get("duration") is not None:
                self.env.process(self._clear_later(target,failure,float(c["duration"])))

    def _clear_later(self,target,failure,delay):
        yield self.env.timeout(max(0,delay))
        self._clear(target,failure)

    def _clear(self,target,failure=None):
        if target in self.nodes:
            n = self.nodes[target]
            if failure: n["faults"].pop(failure,None)
            else: n["faults"].clear()
            if not n["faults"]: n["state"]="healthy"
        else:
            getattr(self,"link_faults",{}).pop(target,None)
        self._event("recovery","Recovered",target)

    def _maintenance(self):
        r = self.config.get("recovery",{})
        interval = max(.01,float(r.get("health_interval",2)))
        while self.env.now < self.duration:
            yield self.env.timeout(interval)
            for k,n in self.nodes.items():
                bad = n["state"] == "failed"
                if r.get("health",False):
                    n["checks"][0] = n["checks"][0]+1 if bad else 0
                    n["checks"][1] = n["checks"][1]+1 if not bad else 0
                    old = n["healthy"]
                    if n["checks"][0] >= r.get("health_failures",2): n["healthy"]=False
                    if n["checks"][1] >= r.get("health_passes",2): n["healthy"]=True
                    if old != n["healthy"]: self._event("health","Healthy" if n["healthy"] else "Unhealthy",k)
                else: n["healthy"] = not bad
                if k == self.primary and not n["healthy"] and r.get("failover") and self.promoted is None:
                    self.env.process(self._promote())
                if r.get("autoscale") and n.get("kind") in ("app","web","service"):
                    elapsed = max(.001,self.env.now)
                    util = (n["cpu_time"]+(self.env.now-n["last"])*n["busy"])/(elapsed*n.get("cores",4)*n["replicas"])
                    n["hot"] = n.get("hot",0)+interval if util > r.get("scale_threshold",.7) else 0
                    if n["hot"] >= r.get("scale_hold",10) and self.env.now-n["scaled"] >= r.get("cooldown",30) and n["replicas"] < r.get("max_instances",5):
                        n["scaled"]=self.env.now
                        n["hot"]=0
                        self.env.process(self._scale(k,float(r.get("startup_s",15))))
            if self.config.get("recovery",{}).get("backup") and self.env.now-self.backup_time >= r.get("backup_interval",30):
                self.backup_time=self.env.now
                self._event("backup","Backup completed")

    def _scale(self,k,delay):
        yield self.env.timeout(max(0,delay))
        n=self.nodes[k]
        n["replicas"] += 1
        # Add physical capacity without replacing resources holding active requests.
        n["cpu"]._capacity += int(n.get("cores",4))
        while n["cpu"].queue and len(n["cpu"].users)<n["cpu"].capacity:
            n["cpu"]._trigger_put(None)
        self._event("scale","Instance started",k)

    def _promote(self):
        yield self.env.timeout(float(self.config.get("recovery",{}).get("failover_s",5)))
        replica = next((k for k,n in self.nodes.items() if n.get("kind")=="replica" and n["state"]!="failed"),None)
        if replica and self.nodes[self.primary]["state"]=="failed":
            self.promoted=replica
            self._event("recovery","Replica promoted",replica,estimated_lost_writes=math.ceil(self.writes*float(self.config.get("recovery",{}).get("replication_lag_ms",200))/1000))

    def _rate(self):
        t=self.env.now
        rate=float(self.traffic.get("rate",10))
        pattern=self.traffic.get("pattern","constant")
        if pattern=="ramp": rate *= max(.01,t/self.duration)
        if pattern=="spike" and .4*self.duration <= t < .6*self.duration: rate *= 5
        if pattern=="burst" and t%10 < 2: rate *= 3
        if pattern=="custom":
            for point in sorted(self.traffic.get("schedule",[]),key=lambda p:p["time"]):
                if t>=point["time"]: rate=float(point["rate"])
        if any("spike" in n["faults"] for n in self.nodes.values()): rate *= 3
        return max(.001,rate)

    def _arrivals(self):
        if self.traffic.get("mode","open")=="closed":
            for _ in range(min(10000,int(self.traffic.get("users",10)))):
                self.env.process(self._user())
            return
        while self.env.now < self.duration:
            rate=self._rate()
            gap=self.rng["arrivals"].expovariate(rate) if self.traffic.get("arrival","poisson")=="poisson" else 1/rate
            yield self.env.timeout(gap)
            if self.env.now < self.duration: self.env.process(self._request())

    def _user(self):
        while self.env.now < self.duration:
            yield self.env.process(self._request())
            yield self.env.timeout(max(.001,float(self.traffic.get("think_s",1))))

    def _request(self):
        types=self.config["types"]
        typ=self.rng["types"].choices(types,weights=[t.get("weight",1) for t in types])[0]
        self.counter+=1
        req=dict(id=self.counter,type=typ.get("id","default"),arrival=self.env.now,start=self.env.now,
                 end=None,status="pending",visited=[],attempts=0,queue_s=0.,processing_s=0.,network_s=0.,reason=None)
        self.requests.append(req)
        deadline=float(typ.get("deadline_s",self.config.get("deadline_s",2)))
        proc=self.env.process(self._path(typ,req))
        result=yield proc | self.env.timeout(max(.001,deadline))
        if proc not in result:
            req["status"]="failed"; req["reason"]="deadline"
        else:
            ok,degraded,reason=result[proc]
            req["status"]="degraded" if ok and degraded else "successful" if ok else "failed"
            req["reason"]=reason
        req["end"]=self.env.now

    def _path(self,typ,req):
        path=typ["path"]
        optional=set(typ.get("optional",[]))
        degraded=False
        previous=None
        for i,key in enumerate(path[:32]):
            if previous is not None:
                edge=self.edges[(previous,key)]
                delay=float(edge.get("latency_ms",2))/1000 + float(typ.get("payload_kb",self.traffic.get("payload_kb",1)))*8/(float(edge.get("bandwidth_mbps",1000))*1000)
                fault=getattr(self,"link_faults",{}).get(f"{previous}->{key}")
                if fault and fault[0]=="latency": delay+=fault[1]/1000
                if fault and fault[0]=="partition": return False,degraded,"partition"
                loss=float(edge.get("loss",0))+(fault[1] if fault and fault[0]=="loss" else 0)
                yield self.env.timeout(delay)
                req["network_s"]+=delay
                if self.rng["loss"].random()<loss:
                    if key in optional: degraded=True; continue
                    return False,degraded,"packet loss"
            n=self.nodes[key]
            if n.get("kind")=="balancer":
                pass
            # A group represents interchangeable instances connected to the same upstream.
            group=n.get("group")
            if group:
                choices=[(k,v) for k,v in self.nodes.items() if v.get("group")==group and (not self.config.get("recovery",{}).get("health") or v["healthy"])]
                if choices:
                    mode=self.config.get("recovery",{}).get("balancing","round_robin")
                    if mode=="least_connections": key,n=min(choices,key=lambda kv:kv[1]["held"])
                    elif mode=="weighted":
                        expanded=[kv for kv in choices for _ in range(max(1,min(100,int(kv[1].get("weight",1)))))]
                        key,n=expanded[self.lb[group]%len(expanded)]
                    else: key,n=choices[self.lb[group]%len(choices)]
                    self.lb[group]+=1
            if n.get("kind")=="primary" and self.promoted: key,n=self.promoted,self.nodes[self.promoted]
            r=self.config.get("recovery",{})
            retries=min(10,max(0,int(r.get("retries",0))))
            success=False
            for attempt in range(retries+1):
                req["attempts"]+=1
                if r.get("breaker") and n["breaker"]=="open":
                    if self.env.now-n["opened"] >= r.get("open_s",10):
                        n["breaker"]="half-open"; n["probes"]=0
                        self._event("breaker","half-open",key)
                    else: break
                proc=self.env.process(self._visit(key,req))
                timeout=float(self.config.get("service_timeout_s",self.config.get("deadline_s",2)))
                outcome=yield proc | self.env.timeout(max(.001,timeout))
                success=proc in outcome and bool(outcome[proc])
                if r.get("breaker"): self._breaker(key,success)
                if success: break
                if attempt<retries:
                    if typ.get("write") and not typ.get("idempotency_key"): break
                    base=float(r.get("backoff_ms",100))/1000
                    delay=min(2,base*(2**attempt))
                    if r.get("jitter",True): delay*=self.rng["jitter"].uniform(.5,1.5)
                    yield self.env.timeout(delay)
            if not success:
                if key in optional and r.get("degrade",True): degraded=True
                else: return False,degraded,"component unavailable: "+key
            previous=path[i]
        return True,degraded,None

    def _breaker(self,key,success):
        n=self.nodes[key]; r=self.config.get("recovery",{})
        if n["breaker"]=="half-open":
            if not success:
                n["breaker"]="open"; n["opened"]=self.env.now
                self._event("breaker","open",key)
            else:
                n["probes"]+=1
                if n["probes"] >= r.get("probes",3):
                    n["breaker"]="closed"; n["history"]=[]
                    self._event("breaker","closed",key)
            return
        n["history"].append(success)
        size=max(1,int(r.get("breaker_window",20)))
        n["history"]=n["history"][-size:]
        if len(n["history"])==size and n["history"].count(False)/size >= r.get("breaker_threshold",.5):
            n["breaker"]="open"; n["opened"]=self.env.now
            self._event("breaker","open",key)

    def _visit(self,key,req):
        n=self.nodes[key]
        req["visited"].append(key)
        if n["state"]=="failed": return False
        mem=float(n.get("base_mb",64))+(n["held"]+1)*float(n.get("request_mb",1))
        if mem > n.get("memory_mb",2048) or "memory" in n["faults"]:
            if n.get("memory_crash"):
                n["state"]="failed"; n["faults"]["crash"]=1
                self._event("failure","Memory exhaustion",key)
            return False
        if n["held"] >= n.get("concurrency",200)*n["replicas"]+n.get("queue",100): return False
        start=self.env.now
        with n["slots"].request() as slot:
            yield slot
            if n["state"]=="failed": return False
            n["held"]+=1
            try:
                with n["cpu"].request() as cpu:
                    yield cpu
                    if n["state"]=="failed": return False
                    wait=self.env.now-start
                    req["queue_s"]+=wait
                    n["peak_queue"]=max(n["peak_queue"],len(n["cpu"].queue)+len(n["slots"].queue))
                    self._touch(n); n["busy"]+=1
                    mean=float(n.get("service_ms",10 if n.get("kind") in ("primary","replica") else 20))/1000
                    if "cpu" in n["faults"]: mean*=max(1,n["faults"]["cpu"])
                    delay=self.rng["service"].expovariate(1/mean) if n.get("distribution","exponential")=="exponential" else mean
                    yield self.env.timeout(delay)
                    self._touch(n); n["busy"]-=1
                    req["processing_s"]+=delay
                return n["state"]!="failed"
            finally: n["held"]-=1

    def advance(self,until):
        if until > self.env.now: self.env.run(until=until)

    def finish(self):
        self.advance(self.duration+max(10,float(self.config.get("deadline_s",2))*3))
        return self.metrics()

    def metrics(self):
        counts=Counter(r["status"] for r in self.requests)
        resolved=sum(counts[k] for k in ("successful","degraded","failed"))
        good=[r["end"]-r["arrival"] for r in self.requests if r["status"] in ("successful","degraded")]
        bad=[r["end"]-r["arrival"] for r in self.requests if r["status"]=="failed"]
        obs=min(self.duration,max(self.env.now,0))
        windows=defaultdict(list)
        for r in self.requests:
            if r["status"] in ("successful","degraded","failed"): windows[int(r["arrival"])].append(r["status"])
        total=math.ceil(obs)
        threshold=float(self.config.get("availability_threshold",.5))
        unavailable=[i for i in range(total) if windows[i] and windows[i].count("failed")/len(windows[i]) >= threshold]
        outages=[]
        for i in unavailable:
            if outages and outages[-1][-1]==i-1: outages[-1].append(i)
            else: outages.append([i])
        down=sum(min(1,obs-i) for i in unavailable)
        util={k: min(1,(n["cpu_time"]+(self.env.now-n["last"])*n["busy"])/(max(.001,obs)*n.get("cores",4)*n["replicas"])) for k,n in self.nodes.items()}
        ratio=lambda v,d: v/d*100 if d else None
        return dict(time=self.env.now,observation=obs,generated=len(self.requests),**{k:counts[k] for k in ("successful","degraded","failed","cancelled","pending")},
          resolved=resolved,success_rate=ratio(counts["successful"],resolved),degraded_rate=ratio(counts["degraded"],resolved),
          error_rate=ratio(counts["failed"],resolved),throughput=(counts["successful"]+counts["degraded"])/obs if obs else None,
          mean_ms=statistics.mean(good)*1000 if good else None,p50_ms=percentile(good,.5)*1000 if good else None,
          p95_ms=percentile(good,.95)*1000 if good else None,p99_ms=percentile(good,.99)*1000 if good else None,
          failed_mean_ms=statistics.mean(bad)*1000 if bad else None,availability=ratio(obs-down,obs),downtime=down,
          mttr=sum(len(x) for x in outages[:-1] if x)/len(outages[:-1]) if len(outages)>1 else (len(outages[0]) if outages and unavailable[-1]<total-1 else None),
          mtbf=(obs-down)/len(outages) if outages else None,attempts=sum(r["attempts"] for r in self.requests),
          utilization=util,peak_queue={k:n["peak_queue"] for k,n in self.nodes.items()})

    def snapshot(self):
        return dict(time=self.env.now,metrics=self.metrics(),nodes=[dict(id=k,state=n["state"],healthy=n["healthy"],
           held=n["held"],busy=n["busy"],queue=len(n["cpu"].queue)+len(n["slots"].queue),
           instances=n["replicas"],breaker=n["breaker"]) for k,n in self.nodes.items()],events=self.events[-100:])
