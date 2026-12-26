import React,{useMemo} from 'react';
import {ReactFlow,Background,Controls,Handle,Position,Node,NodeProps,Connection} from '@xyflow/react';
import {Activity,Network,Server,Database,Globe,GitBranch,Shield,Layers,Box,Radio,Play,Pause,Square,RotateCcw,StepForward,SlidersHorizontal,TriangleAlert,Save,ChevronDown,Timer,ArrowUpRight,Boxes,ChartNoAxesCombined,FlaskConical,History,BookOpen,Settings,Container,Zap,PanelLeft,CheckCircle2} from 'lucide-react';

const icons:Record<string,typeof Server>={client:Globe,web:Globe,app:Server,gateway:GitBranch,balancer:Network,primary:Database,replica:Database,cache:Layers,auth:Shield,payment:Box,notification:Radio,queue:Layers,router:Network};
const colors:Record<string,string>={client:'violet',web:'blue',app:'blue',gateway:'violet',balancer:'cyan',primary:'amber',replica:'amber',cache:'cyan',auth:'violet'};
function ComponentNode({data,selected}:NodeProps){
 const Icon=icons[String(data.kind)]||Server;
 const state=String(data.state||'healthy');
 return <div className={'component-node '+(selected?'node-selected':'')}>
  <Handle type="target" position={Position.Left}/>
  <div className={'node-icon '+(colors[String(data.kind)]||'blue')}><Icon size={19}/></div>
  <div className="node-copy"><b>{String(data.name)}</b><span><i className={'state-dot '+state}/>{state}</span></div>
  <Handle type="source" position={Position.Right}/>
 </div>
}
const nodeTypes={component:ComponentNode};
const groups=[
 {label:'Workspace',items:[['Designer & Simulator',Boxes],['Monitoring',Activity],['Comparison',ChartNoAxesCombined]]},
 {label:'Research',items:[['Experiments',FlaskConical],['Analysis',Zap],['History & Reports',History]]},
 {label:'System',items:[['Docker Lab',Container],['Documentation',BookOpen],['Settings',Settings]]}
] as const;
export function Sidebar({page,pg}:{page:string,pg:(s:string)=>void}){
 return <aside className="sidebar"><div className="brand"><div className="logo"><Activity size={24} strokeWidth={2.5}/></div><div><b>ChaosLab</b><small>Infrastructure lab</small></div></div>
  <div className="workspace-badge"><span className="workspace-avatar"><PanelLeft size={16}/></span><div><b>Local workspace</b><small>Research environment</small></div></div>
  <nav>{groups.map(g=><div className="nav-group" key={g.label}><div className="nav-label">{g.label}</div>{g.items.map(([name,Icon])=><button key={name} aria-label={name==='Designer & Simulator'?'Simulator':name} title={name==='Designer & Simulator'?'Simulator':name} className={page===name?'active':''} onClick={()=>pg(name)}><Icon size={18}/><span>{name==='Designer & Simulator'?'Simulator':name}</span></button>)}</div>)}</nav>
  <div className="sidefoot"><span className="sidefoot-icon"><Shield size={17}/></span><div><b>Local environment</b><small>Isolated simulation</small></div></div>
 </aside>
}
export function WorkspaceHeader({page,connected,run}:{page:string,connected:boolean,run:any}){
 const sim=page==='Designer & Simulator';
 return <><div className="topbar"><div className="breadcrumb"><PanelLeft size={15}/><span>Workspace</span><span className="crumb-divider">/</span><b>{sim?'Simulator':page}</b></div><div className="environment"><span className="state-dot healthy"/> Local environment</div></div>
 <header className="page-heading"><div><div className="eyebrow"><span className="eyebrow-line"/> {sim?'SIMULATION WORKSPACE':'CHAOSLAB WORKSPACE'}</div><h1>{sim?'Infrastructure simulator':page}</h1><p>{sim?'Design topology, run traffic and observe recovery in real time.':'Explore your local infrastructure experiments.'}</p></div>
 <span className="pill"><span className={'state-dot '+(run&&!connected?'recovering':'healthy')}/>{run?(connected?'Live connection':'Reconnecting'):'Ready to run'}</span></header></>
}
type Props={config:any,catalog:any,snap:any,run:any,selected:string,sel:(v:string)=>void,target:string,st:(v:string)=>void,failure:string,sf:(v:string)=>void,load:(c:any)=>void,change:(k:string,v:any)=>void,editNode:(k:string,v:any)=>void,action:(k:string,b?:any)=>any,speed:number,spc:(v:number)=>void,guard:(fn:()=>Promise<void>)=>any,api:(p:string,m?:string,b?:any)=>Promise<any>,positions:Record<string,{x:number,y:number}>,pos:React.Dispatch<React.SetStateAction<Record<string,{x:number,y:number}>>>};
export function Workspace(p:Props){
 const {config:c,catalog,snap,run,selected,sel,target,st,failure,sf,load,change,editNode,action,speed,spc,guard,api,positions,pos}=p;
 const state=snap?.status||'CREATED'; const running=state==='RUNNING'; const active=running||state==='PAUSED';
 const metric=snap?.metrics||{};
 const node=c.nodes.find((n:any)=>n.id===selected);
 const graph=useMemo(()=>{
  const depth:Record<string,number>={}; c.nodes.forEach((n:any)=>depth[n.id]=0);
  for(let i=0;i<c.nodes.length;i++){let changed=false;for(const e of c.edges){if(depth[e.target]<=depth[e.source] && depth[e.source]<c.nodes.length-1){depth[e.target]=depth[e.source]+1;changed=true}}if(!changed)break}
  const levels:Record<number,string[]>={};for(const n of c.nodes)(levels[depth[n.id]]??=[]).push(n.id);
  return c.nodes.map((n:any)=>{const row=levels[depth[n.id]],idx=row.indexOf(n.id);const live=snap?.nodes.find((x:any)=>x.id===n.id);
   return {id:n.id,type:'component',position:positions[n.id]||{x:depth[n.id]*175,y:(idx-(row.length-1)/2)*92+160},selected:n.id===selected,data:{name:n.id,kind:n.kind,state:live?.state||'healthy'}} as Node
  })
 },[c,snap,positions,selected]);
 const edges=useMemo(()=>c.edges.map((e:any)=>({id:e.source+'->'+e.target,source:e.source,target:e.target,animated:running,style:{stroke:'#568fca',strokeWidth:1.7},type:'smoothstep'})),[c,running]);
 const connect=(e:Connection)=>{if(e.source&&e.target)change('edges',[...c.edges,{source:e.source,target:e.target,latency_ms:2,bandwidth_mbps:1000,loss:0}])};
 const cards=[{label:'Availability',v:metric.availability,unit:'%',icon:Shield,tone:'green'},{label:'Throughput',v:metric.throughput,unit:'req/s',icon:Activity,tone:'blue'},{label:'P95 latency',v:metric.p95_ms,unit:'ms',icon:Timer,tone:'violet'},{label:'Error rate',v:metric.error_rate,unit:'%',icon:TriangleAlert,tone:'amber'}];
 return <>
 <div className="metrics-grid">{cards.map(({label,v,unit,icon:Icon,tone})=><div className="metric-tile" key={label}><div className="metric-top"><span className={'metric-icon '+tone}><Icon size={17}/></span><span>{label}</span></div><div className="metric-value">{typeof v==='number'?v.toFixed(1):'—'} <small>{unit}</small></div><div className="metric-caption">{typeof v==='number'?'Current run':'Awaiting simulation'}</div></div>)}</div>
 <div className="workspace-grid"><section className="canvas-panel">
 <div className="canvas-heading"><div className="heading-icon"><Network size={19}/></div><div><h2>Infrastructure topology</h2><p>{c.nodes.length} components <span>·</span> {c.edges.length} connections</p></div><span className="canvas-tag">DESIGN CANVAS</span></div>
 <div className="runbar"><div className="run-state"><span className={'state-dot '+(running?'healthy':'recovering')}/><div><b>{state==='CREATED'?'Run controls':state.charAt(0)+state.slice(1).toLowerCase()}</b><small>{(snap?.time||0).toFixed(2)} s elapsed</small></div></div>
 <div className="run-actions"><button className="primary" disabled={active} onClick={()=>action('start')}><Play size={15} fill="currentColor"/> Start</button>
 <button title={state==='PAUSED'?'Resume':'Pause'} disabled={!active} onClick={()=>action(state==='PAUSED'?'resume':'pause')}>{state==='PAUSED'?<Play size={16}/>:<Pause size={16}/>}</button>
 <button title="Stop" disabled={!active} onClick={()=>action('stop')}><Square size={15}/></button><button title="Reset" disabled={!run} onClick={()=>action('reset')}><RotateCcw size={15}/></button>
 <button title="Step" disabled={state!=='PAUSED'} onClick={()=>action('step')}><StepForward size={15}/></button>
 <select aria-label="Simulation speed" value={speed} onChange={e=>{const v=+e.target.value;spc(v);if(run)action('speed',{speed:v})}}>{[1,2,5,10,50].map(v=><option key={v} value={v}>{v}×</option>)}</select></div></div>
 <div className="canvas-flow"><ReactFlow nodes={graph} edges={edges} nodeTypes={nodeTypes} onNodeClick={(_,n)=>{sel(n.id);st(n.id)}} onNodeDragStop={(_,n)=>pos(old=>({...old,[n.id]:n.position}))} onConnect={connect} fitView fitViewOptions={{padding:.12,maxZoom:1}} minZoom={.25} maxZoom={1.5}>
 <Background color="#29415c" gap={20} size={1.4}/><Controls showInteractive={false}/></ReactFlow></div>
 <div className="canvas-footer"><div className="legend"><span><i className="state-dot healthy"/> Healthy</span><span><i className="state-dot busy"/> Busy</span><span><i className="state-dot failed"/> Failed</span></div><span className="canvas-hint">Drag to arrange · Select to inspect</span></div>
 
 </section>
 <section className="inspector"><div className="inspector-head"><div className="heading-icon"><SlidersHorizontal size={18}/></div><div><h2>Inspector</h2><p>Configure your experiment</p></div></div>
 <div className="inspector-body"><div className="section-label">Architecture</div>
 <label>Template<select value="" onChange={e=>load(catalog.templates[e.target.value])}><option value="">Load template</option>{Object.keys(catalog.templates).map(k=><option key={k} value={k}>Template {k}</option>)}</select></label>
 <label>Scenario<select value="" onChange={e=>load(catalog.scenarios[+e.target.value].config)}><option value="" disabled>Choose scenario</option>{catalog.scenarios.map((s:any,i:number)=><option key={i} value={i}>{s.name}</option>)}</select></label>
 <label>Component<select value="" onChange={e=>{const kind=e.target.value,id=kind+Date.now().toString().slice(-5);change('nodes',[...c.nodes,{id,kind}]);sel(id)}}><option value="" disabled>Add component</option>{catalog.kinds.map((k:string)=><option key={k}>{k}</option>)}</select></label>
 {node&&<details open><summary>Selected · {node.id}<ChevronDown size={14}/></summary>{[['cores',4],['concurrency',200],['queue',100],['service_ms',20],['memory_mb',2048]].map(([k,d])=><label key={k}>{String(k).replace('_',' ')}<input type="number" min={0} value={node[k]??d} onChange={e=>editNode(String(k),+e.target.value)}/></label>)}
 <button onClick={()=>{change('nodes',c.nodes.filter((n:any)=>n.id!==selected));change('edges',c.edges.filter((e:any)=>e.source!==selected&&e.target!==selected));sel('')}}>Remove component</button></details>}
 <div className="field-pair"><label>Traffic / s<input type="number" min="1" value={c.traffic.rate} onChange={e=>change('traffic',{...c.traffic,rate:+e.target.value})}/></label>
 <label>Duration (s)<input type="number" min="1" value={c.duration} onChange={e=>change('duration',+e.target.value)}/></label></div>
 <button className="save-btn" onClick={()=>guard(async()=>{await api('/projects','POST',{name:c.name||'Architecture',config:c})})}><Save size={15}/> Save project</button>
 <details><summary><span><TriangleAlert size={15}/> Failure controls</span><ChevronDown size={14}/></summary>
 <label>Target<select value={target} onChange={e=>st(e.target.value)}>{c.nodes.map((n:any)=><option key={n.id}>{n.id}</option>)}{c.edges.map((e:any)=><option key={e.source+e.target}>{e.source+'->'+e.target}</option>)}</select></label>
 <label>Failure type<select value={failure} onChange={e=>sf(e.target.value)}>{catalog.failures.map((f:string)=><option key={f}>{f}</option>)}</select></label>
 <button className="danger" disabled={!active} onClick={()=>action('inject-failure',{target,failure,value:failure==='latency'?150:1})}>Inject failure</button>
 <button disabled={!active} onClick={()=>action('recover',{target})}>Recover target</button></details>
 <details><summary><span><CheckCircle2 size={15}/> Recovery strategies</span><ChevronDown size={14}/></summary>
 {['health','restart','failover','autoscale','breaker','backup','degrade'].map(k=><label className="check" key={k}><input type="checkbox" checked={!!c.recovery?.[k]} onChange={e=>change('recovery',{...c.recovery,[k]:e.target.checked})}/>{k}</label>)}</details>
 </div></section></div>
 </>
}

