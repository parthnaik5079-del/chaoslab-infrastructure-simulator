"""Editable architecture and scenario definitions."""
from copy import deepcopy

def template(name="A"):
    def node(id,kind,**kw): return dict(id=id,kind=kind,**kw)
    def edge(a,b): return dict(source=a,target=b,latency_ms=2,bandwidth_mbps=1000,loss=0)
    if name=="A":
        nodes=[node("client","client"),node("web","web"),node("db","primary",service_ms=10)]
        edges=[edge("client","web"),edge("web","db")]
        path=["web","db"]
    elif name in ("B","C"):
        nodes=[node("client","client"),node("lb","balancer"),node("app1","app",group="apps"),node("app2","app",group="apps"),node("db","primary",service_ms=10)]
        edges=[edge("client","lb"),edge("lb","app1"),edge("lb","app2"),edge("app1","db"),edge("app2","db")]
        path=["lb","app1","db"]
        if name=="C":
            nodes.append(node("replica","replica",service_ms=10))
            edges.append(edge("app1","replica"))
    elif name=="D":
        nodes=[node("client","client"),node("gateway","gateway")]+[node(k,k) for k in ("auth","service","payment","notification","queue","primary")]
        edges=[edge("client","gateway"),edge("gateway","auth"),edge("auth","service"),edge("service","payment"),edge("payment","primary"),edge("primary","queue"),edge("queue","notification")]
        path=["gateway","auth","service","payment","primary","queue","notification"]
    elif name=="E":
        nodes=[node("client","client"),node("app","app"),node("cache","cache",service_ms=3),node("db","primary",service_ms=10)]
        edges=[edge("client","app"),edge("app","cache"),edge("cache","db")]
        path=["app","cache","db"]
    else: raise ValueError("Unknown template")
    return dict(name="Template "+name,nodes=nodes,edges=edges,types=[dict(id="read",path=path,weight=1)],
      duration=60,seed=42,traffic=dict(mode="open",rate=20,arrival="poisson",pattern="constant",payload_kb=1),
      recovery=dict(health=name in ("B","C"),failover=name=="C",balancing="round_robin"))

SCENARIOS=["Single server crash","Redundant server recovery","Database failover","E-commerce spike","App database latency","Microservice cascade","Circuit breaker","Cache outage"]
def scenario(index):
    name=SCENARIOS[index]
    c=template(["A","B","C","B","A","D","A","E"][index])
    c["name"]=name
    target=["web","app1","db","app1","web","payment","db","cache"][index]
    failure=["crash","crash","database","spike","latency","service","database","cache"][index]
    c["failures"]=[dict(time=15,target=target,failure=failure,duration=15,value=150 if index==4 else 1)]
    if index==4: c["failures"][0]["target"]="web->db"
    if index==3: c["recovery"]["autoscale"]=True
    if index==6: c["recovery"].update(breaker=True,retries=2)
    return c

