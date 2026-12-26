import argparse,json
from app.scenarios.catalog import template,scenario
from .engine import Engine
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--template",default="A")
    p.add_argument("--scenario",type=int)
    a=p.parse_args()
    e=Engine(scenario(a.scenario) if a.scenario is not None else template(a.template))
    print(json.dumps(e.finish(),indent=2))

