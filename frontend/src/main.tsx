import React,{useEffect,useMemo,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {ReactFlow,Background,Controls,addEdge,applyNodeChanges,Node,Edge,Connection,NodeChange} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import {LineChart,Line, XAxis,YAxis,Tooltip,ResponsiveContainer} from 'recharts';
import {Activity,Boxes,ChartNoAxesCombined,FlaskConical,History,FileText,Container,BookOpen,Settings,Play,Pause,Square,RotateCcw,Server, Zap} from 'lucide-react';
import './style.css';
import './theme.css';
import {Workspace,Sidebar,WorkspaceHeader} from './Workspace';
const base=import.meta.env.VITE_API_URL||'';
async function api(path:string,method='GET',body?:unknown):Promise<any>{
 const r=await fetch(base+'/api'+path,{method,headers:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});
 const data=await r.json(); if(!r.ok) throw Error(data.detail?.message||JSON.stringify(data.detail)); return data;
}
const sections=[['Designer & Simulator',Boxes],['Monitoring',Activity],['Comparison',ChartNoAxesCombined],['Experiments',FlaskConical],['Analysis',Zap],['History & Reports',History],['Docker Lab',Container],['Documentation',BookOpen],['Settings',Settings]] as const;
function App(){
 const [catalog,cat]=useState<any>(null),[config,cfg]=useState<any>(null),[run,setRun]=useState<any>(null),[snap,ss]=useState<any>(null),[page,pg]=useState('Designer & Simulator'),[error,err]=useState(''),[selected,sel]=useState(''),[target,st]=useState(''),[failure,sf]=useState('crash'),[history,sh]=useState<any[]>([]),[projects,sp]=useState<any[]>([]),[connected,conn]=useState(false),[samples,sm]=useState<any[]>([]),[speed,spc]=useState(1),[comp,sc]=useState<string[]>([]),[comparison,cmp]=useState<any>(null),[batch,sb]=useState<any>(null);
 const guard=async(fn:()=>Promise<void>)=>{try{err('');await fn()}catch(e){err(String(e))}};
 useEffect(()=>{guard(async()=>{let c=await api('/catalog');cat(c);cfg(c.templates.B);st('app1')})},[]);
 useEffect(()=>{if(!run?.id)return;let socket:WebSocket|undefined,t:ReturnType<typeof setTimeout>,alive=true;
 const open=()=>{if(!alive)return;const url=base?base.replace(/^http/,'ws'):location.origin.replace(/^http/,'ws');socket=new WebSocket(url+'/ws/experiments/'+run.id);
 socket.onopen=()=>conn(true);socket.onmessage=e=>{let s=JSON.parse(e.data);ss(s);sm(old=>[...old,{time:+s.time.toFixed(2),...s.metrics}].slice(-250))};
 socket.onclose=()=>{conn(false);if(alive)t=setTimeout(open,1000)};socket.onerror=()=>socket?.close()};open();
 return()=>{alive=false;clearTimeout(t);socket?.close()}},[run?.id]);
 useEffect(()=>{if(['History & Reports','Comparison','Analysis','Experiments'].includes(page))guard(async()=>{sh(await api('/experiments'));sp(await api('/projects'))})},[page,snap?.status]);
 const nodes:Node[]=useMemo(()=>config?.nodes.map((n:any,i:number)=>({id:n.id,position:{x:(i%3)*210+20,y:Math.floor(i/3)*120+30},data:{label:n.id+' · '+n.kind+' · '+(snap?.nodes.find((x:any)=>x.id===n.id)?.state||'healthy')},style:{background:'#182c44',color:'#e1edff',border:'1px solid '+(snap?.nodes.find((x:any)=>x.id===n.id)?.state==='failed'?'#ef5350':'#447db2'),borderRadius:8,width:165,fontSize:12}}))||[],[config,snap]);
 const edges:Edge[]=useMemo(()=>config?.edges.map((e:any)=>({id:e.source+'->'+e.target,source:e.source,target:e.target,animated:snap?.status==='RUNNING',style:{stroke:'#619bd4'}}))||[],[config,snap]);
 const [positions,pos]=useState<Record<string,{x:number,y:number}>>({});
 const display=nodes.map(n=>({...n,position:positions[n.id]||n.position}));
 const action=async(kind:string,body:any={})=>guard(async()=>{if(kind==='start'&&(!run||['COMPLETED','STOPPED','FAILED'].includes(snap?.status))){let r=await api('/experiments','POST',{config});setRun(r);ss(r);sm([]);let s=await api('/experiments/'+r.id+'/actions/start','POST',{});ss(s)}else if(run){let s=await api('/experiments/'+run.id+'/actions/'+kind,'POST',body);if(kind==='reset'||kind==='replay'){setRun(s);sm([])}ss(s)}});
 const change=(key:string,value:any)=>cfg((c:any)=>({...c,[key]:value}));
 const editNode=(key:string,value:any)=>change('nodes',config.nodes.map((n:any)=>n.id===selected?{...n,[key]:value}:n));
 const load= (c:any)=>{cfg(c);setRun(null);ss(null);sm([]);sel('');pos({});st(c.nodes[0].id);pg('Designer & Simulator')};
 const onConnect=(c:Connection)=>{if(c.source&&c.target)change('edges',[...config.edges,{source:c.source,target:c.target,latency_ms:2,bandwidth_mbps:1000,loss:0}])};
 const metric=snap?.metrics||{};
 const chart=useMemo(()=>samples.filter((_,i)=>i%4===0),[samples]);
 if(!config||!catalog)return <main>Loading ChaosLab… {error}</main>;
 const node=config.nodes.find((n:any)=>n.id===selected);
 return <div className="shell"><Sidebar page={page} pg={pg}/><main><WorkspaceHeader page={page} connected={connected} run={run}/>
 {error&&<div className="error" onClick={()=>err('')}>{error} ×</div>}
 {page==='Designer & Simulator'&&<Workspace config={config} catalog={catalog} snap={snap} run={run} selected={selected} sel={sel} target={target} st={st} failure={failure} sf={sf} load={load} change={change} editNode={editNode} action={action} speed={speed} spc={spc} guard={guard} api={api} positions={positions} pos={pos}/>}
 {['Designer & Simulator','Monitoring'].includes(page)&&<>{page==='Monitoring'&&<div className="cards">{[['Availability',metric.availability,'%'],['Throughput',metric.throughput,'req/s'],['P95 latency',metric.p95_ms,'ms'],['Errors',metric.error_rate,'%']].map(([k,v,u])=><div className="panel card" key={String(k)}><small>{k}</small><strong>{typeof v==='number'?v.toFixed(1)+' '+u:'N/A'}</strong></div>)}</div>}<div className="insights-grid">
 <section className="panel chart"><h3>Response time and traffic</h3><ResponsiveContainer width="100%" height={170}><LineChart data={chart}><XAxis dataKey="time" unit="s" stroke="#91a5bd"/><YAxis stroke="#91a5bd"/><Tooltip/><Line dataKey="p95_ms" name="P95 (ms)" stroke="#53a8ff" dot={false} isAnimationActive={false}/><Line dataKey="throughput" name="Throughput (req/s)" stroke="#38c5a0" dot={false} isAnimationActive={false}/></LineChart></ResponsiveContainer></section>
 <section className="panel logs"><h3>Event timeline</h3>{(snap?.events||[]).slice(-8).reverse().map((e:any,i:number)=><div key={i}><small>{e.time.toFixed(2)} s</small> {e.kind} · {e.message} {e.target}</div>)}{!snap&&<small>Start a run to view events.</small>}</section></div></>}
 {page==='Experiments'&&<section className="panel content"><h3>Batch experiment</h3><p>Run the current architecture with three consecutive seeds.</p><button className="primary" onClick={()=>guard(async()=>sb(await api('/batch','POST',{config,repetitions:3})))}>Run batch</button><pre>{batch&&JSON.stringify(batch.summary,null,2)}</pre><h3>Saved projects</h3>{projects.map(p=><p key={p.id}>{p.name} <button onClick={()=>load(p.config)}>Open</button></p>)}</section>}
 {['History & Reports','Comparison','Analysis'].includes(page)&&<section className="panel content"><h3>Saved runs</h3>{history.map(r=><div className="row" key={r.id}><input type="checkbox" checked={comp.includes(r.id)} onChange={e=>sc(e.target.checked?[...comp,r.id]:comp.filter(x=>x!==r.id))}/><span>{r.config.name} · {r.id.slice(0,8)} · {r.state}</span><button onClick={()=>guard(async()=>{let d=await api('/experiments/'+r.id+'/result');cmp(d.analysis);})}>Analyze</button>{['pdf','csv','json'].map(f=><a key={f} href={base+'/api/experiments/'+r.id+'/report/'+f}>{f}</a>)}<button onClick={()=>guard(async()=>{let d=await api('/experiments/'+r.id+'/actions/replay','POST',{});setRun(d);ss(d);sm([]);cfg(r.config);pg('Designer & Simulator')})}>Replay</button></div>)}
 <button onClick={()=>guard(async()=>cmp(await api('/compare','POST',{ids:comp})))}>Compare selected</button><pre>{comparison&&JSON.stringify(comparison,null,2)}</pre></section>}
 {page==='Docker Lab'&&<section className="panel content">Docker Lab is unavailable in this installation. The simulator runs locally without Docker.</section>}
 {page==='Documentation'&&<section className="panel content"><h3>Local API</h3><a href={base+'/docs'} target="_blank">Open API documentation</a><p>Select a template, edit components and connect them using the topology handles. Start a run, then inject a failure or pause and step through time.</p></section>}
 {page==='Settings'&&<section className="panel content"><h3>Traffic settings</h3><label>Mode<select value={config.traffic.mode} onChange={e=>change('traffic',{...config.traffic,mode:e.target.value})}><option>open</option><option>closed</option></select></label><label>Pattern<select value={config.traffic.pattern} onChange={e=>change('traffic',{...config.traffic,pattern:e.target.value})}>{['constant','ramp','spike','burst','custom'].map(k=><option key={k}>{k}</option>)}</select></label><label>Seed<input type="number" value={config.seed} onChange={e=>change('seed',+e.target.value)}/></label></section>}
 </main></div>
}
createRoot(document.getElementById('root')!).render(<App/>);
