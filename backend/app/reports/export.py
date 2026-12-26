import io,json,csv
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4

def export(run,fmt):
    if fmt=="json": return json.dumps(run,indent=2).encode(),"application/json"
    if fmt=="csv":
        out=io.StringIO(); w=csv.writer(out); w.writerow(["metric","value"])
        for k,v in run.get("metrics",{}).items(): w.writerow([k,json.dumps(v) if isinstance(v,(dict,list)) else v])
        return out.getvalue().encode(),"text/csv"
    if fmt!="pdf": raise ValueError("Unsupported report format")
    out=io.BytesIO(); c=canvas.Canvas(out,pagesize=A4); width,height=A4
    c.setTitle("ChaosLab experiment report")
    c.setFont("Helvetica-Bold",18); c.drawString(40,height-45,"ChaosLab experiment report")
    y=height-75
    def line(s):
        nonlocal y
        if y<50: c.showPage(); y=height-40
        c.setFont("Helvetica",10); c.drawString(40,y,str(s)[:95]); y-=15
    line("Run: "+run.get("id","")); line("Created: "+run.get("created",""))
    line("Architecture")
    nodes=run["config"]["nodes"]; pos={}
    for i,n in enumerate(nodes):
        x=50+(i%3)*165; yy=y-(i//3)*55
        pos[n["id"]]=(x,yy)
    if nodes:
        for e in run["config"]["edges"]:
            a,b=pos[e["source"]],pos[e["target"]]
            c.line(a[0]+55,a[1]-12,b[0]+55,b[1]-12)
        for n in nodes:
            x,yy=pos[n["id"]]; c.setFillColorRGB(.85,.92,1); c.rect(x,yy-25,110,25,fill=1); c.setFillColorRGB(0,0,0); c.drawString(x+4,yy-16,n["id"][:17])
        y-=((len(nodes)+2)//3)*55+15
    line("Configuration and workload"); line(json.dumps(run["config"].get("traffic",{})))
    line("Failures: "+json.dumps(run["config"].get("failures",[])))
    line("Recovery: "+json.dumps(run["config"].get("recovery",{})))
    line("Metrics")
    for k,v in run.get("metrics",{}).items(): line(f"{k}: {v}")
    line("Analysis")
    for e in run.get("analysis",{}).get("timeline",[]): line(f'{e["time"]:.2f}s {e["kind"]} {e["message"]} {e.get("target","")}')
    for r in run.get("analysis",{}).get("recommendations",[]): line(f'{r["component"]}: {r["change"]} (unverified)')
    line("Conclusion: review measured availability, latency and resource use against your SLOs.")
    line("Limitations: simulated resources and illustrative assumptions; no production measurements.")
    c.save(); return out.getvalue(),"application/pdf"

