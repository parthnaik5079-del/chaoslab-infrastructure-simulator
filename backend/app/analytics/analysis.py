import networkx as nx

def analyze(config,metrics,events):
    graph=nx.DiGraph()
    graph.add_nodes_from(n["id"] for n in config["nodes"])
    graph.add_edges_from((e["source"],e["target"]) for e in config["edges"])
    spof=[]
    for typ in config["types"]:
        path=typ["path"]
        for k in path:
            if k not in typ.get("optional",[]) and not any(n.get("group") and n.get("group")==next(x for x in config["nodes"] if x["id"]==k).get("group") and n["id"]!=k for n in config["nodes"]):
                if k not in spof: spof.append(k)
    rec=[]
    for k,v in metrics.get("utilization",{}).items():
        if v>.7:
            rec.append(dict(problem="High CPU utilization",component=k,evidence=f"{v:.1%} busy core time",change="Add CPU capacity or enable autoscaling",benefit="Lower queueing delay",tradeoff="Higher resource cost",verified=False))
    for k,v in metrics.get("peak_queue",{}).items():
        if v>0:
            rec.append(dict(problem="Queue contention",component=k,evidence=f"Peak queue {v}",change="Review concurrency and service capacity",benefit="Lower waiting time",tradeoff="Additional capacity may cost more",verified=False))
    failures=[e for e in events if e["kind"]=="failure"]
    return dict(single_points=spof,root_cause=failures[0] if failures else None,
      timeline=[e for e in events if e["kind"] in ("failure","recovery","breaker","scale","health")],
      bottlenecks=sorted(metrics.get("utilization",{}).items(),key=lambda x:-x[1]),recommendations=rec)

