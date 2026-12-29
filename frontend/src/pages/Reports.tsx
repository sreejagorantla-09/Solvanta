import {Loading} from "../Feedback"
import {useEffect,useState} from "react"
import {Bar,BarChart,CartesianGrid,ResponsiveContainer,Tooltip,XAxis,YAxis,Legend} from "recharts"
import {request} from "../services/tickets"

const path="admin/reports/"
type Counts=Record<string,number>
type Stats={categories:Counts;priorities:Counts;trend:{day:string;tickets:number}[]}&Counts
type Run={id:string;measured_at:string}
type Case={id:string;kind:string;category:string;prediction:string;relevant:string[];top:Record<string,string[]>;
  decision:string;escalate:boolean;reason:string;leak:boolean;safe:boolean;citation:string|null;grounded:boolean}
type Report={version:string;fingerprint:string;measured_at:string;configuration:{embedding:string;revision:string;triage:string;corpus:number;n:number;answerable:number;calibration:number;environment:string};
 quality:Record<string,number|null>;retrieval:Record<string,{mean_ms:number;p95_ms:number;empty_correct:number}&Record<string,Counts>>;
 thresholds:Counts[];cases:Case[]}
const percent=(v:number|null)=>v==null?"N/A":(100*v).toFixed(1)+"%"
const format=(n:number|null)=>n==null?"N/A":n.toFixed(2)
const names:Record<string,string>={keyword:"Keyword",semantic:"Semantic",hybrid:"Hybrid",metadata:"Hybrid + filters",chunks:"64-character chunks"}
const quality:Record<string,string>={accuracy:"Triage accuracy",macro_f1:"Macro F1",groundedness:"Grounded drafts",citations:"Correct citations",escalation_precision:"Escalation precision",escalation_recall:"Escalation recall",unsafe_auto:"Unsafe auto-response",pii_leakage:"PII leakage"}

function Tiles({items}:{items:Record<string,string|number>}){
 return <div className="metrics">{Object.entries(items).map(([name,value])=><div className="panel" key={name}><span>{name}</span><strong>{value}</strong></div>)}</div>
}
function Download({data,name}:{data:unknown;name:string}){
 return <button onClick={()=>{
  const a=document.createElement("a")
  a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}))
  a.download=name+".json";a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
 }}>Export JSON</button>
}

function Analytics(){
 const [data,set]=useState<Stats>()
 const [error,warn]=useState("")
 useEffect(()=>{request<Stats>(path+"analytics").then(set).catch(e=>warn(e.message))},[])
 if(error)return <p role="alert">{error}</p>
 if(!data)return <Loading label="Loading ticket data…"/>
 const d=data
 const ratio=(a:number,b:number)=>percent(b?a/b:null)
 return <>
  <div className="flex items-center justify-between flex-wrap gap-3"><p>All tickets, including demonstration records. {d.total<30&&"Small sample. Interpret rates cautiously."}</p><Download data={d} name="ticket-analytics"/></div>
  <Tiles items={{"Total tickets":d.total,"Open":d.open,"Resolved or closed":d.resolved,"Active escalations":d.escalated}}/>
  <section className="panel space-y-4"><h2>Tickets submitted · last 30 days</h2>
   <ResponsiveContainer width="100%" height={220}><BarChart data={d.trend}>
    <CartesianGrid vertical={false} stroke="#ede3d4"/><XAxis dataKey="day" tickFormatter={v=>v.slice(5)} minTickGap={24} fontSize={12}/>
    <YAxis allowDecimals={false} width={32}/><Tooltip cursor={{fill:"#f6eee1"}} contentStyle={{borderRadius:8,borderColor:"#dfd0bb",fontSize:13}}/><Bar maxBarSize={46} dataKey="tickets" fill="var(--color-burnt)" radius={[4,4,0,0]}/>
   </BarChart></ResponsiveContainer>
   <p className="text-sm">UTC · {d.trend.reduce((a,r)=>a+r.tickets,0)} tickets during this period</p>
  </section>
  <div className="grid gap-5 lg:grid-cols-2">{Object.entries({"Category":d.categories,"Priority":d.priorities}).map(([label,counts])=>
   <section key={label} className="panel space-y-3"><h2>{label}</h2>
    {!d.total&&<p>No tickets yet.</p>}
    {Object.entries(counts).sort((a,b)=>b[1]-a[1]).map(([key,n])=><div key={key} className="pipelineRow"><span className="capitalize">{key}</span><progress aria-label={key} value={n} max={d.total}/><strong>{n}</strong></div>)}
   </section>)}</div>
  <section className="panel space-y-4"><h2>Resolution performance</h2>
   <p>Mean time to resolution · <strong>{d.hours==null?"N/A":format(d.hours)+" hours"}</strong></p>
   <p className="text-sm">Creation to latest resolution for currently resolved or closed tickets with timestamps. Open counts only the Open status. Active escalations count distinct unresolved tickets with open referrals.</p>
   {([["AI acceptance","Approved or edited / all approved, edited or rejected suggestions",d.accepted,d.reviewed],
    ["Confirmed automatic resolutions","Customer-confirmed automatic replies / delivered automatic replies",d.confirmed,d.auto],
    ["Human review","Human review decisions / all recorded resolution decisions",d.review,d.decisions],
    ["Reopened tickets","Ever reopened / ever resolved tickets",d.reopened,d.ever_resolved]] as const).map(([label,desc,n,total])=>
     <div key={label} className="pipelineRow"><span><strong>{label}</strong><br/>{desc}</span><small>{n} / {total}</small><strong>{ratio(n,total)}</strong></div>)}
  </section>
 </>
}

function Evaluation(){
 const [runs,setRuns]=useState<Run[]>([])
 const [source,choose]=useState("local")
 const [data,set]=useState<Report>()
 const [error,warn]=useState("")
 const [dbError,dbWarn]=useState("")
 const [k,limit]=useState("5")
 const [method,select]=useState("metadata")
 const [busy,lock]=useState(false)
 const [notice,announce]=useState("")
 async function history(){
  try{setRuns(await request<Run[]>(path+"history"));dbWarn("")}catch(e){dbWarn((e as Error).message)}
 }
 useEffect(()=>{void history()},[])
 useEffect(()=>{
  let valid=true
  set(undefined);warn("")
  request<Report>(path+(source==="local"?"local":"runs/"+source)).then(r=>{if(valid)set(r)}).catch(e=>{if(valid)warn(e.message)})
  return ()=>{valid=false}
 },[source])
 async function save(){
  lock(true);announce("")
  try{
   const result=await request<{id:string}>(path+"import","POST")
   await history();choose(result.id);announce("Saved run selected. Identical imports share one history entry.")
  }catch(e){dbWarn((e as Error).message)}finally{lock(false)}
 }
 const cfg=data?.configuration
 const q=data?.quality
 const results=Object.entries(data?.retrieval||{}).map(([name,r])=>({method:names[name]||name,recall:r[k].recall,precision:r[k].precision,mrr:r[k].mrr,ms:r.mean_ms,p95:r.p95_ms,empty:r.empty_correct}))
 const failures=(data?.cases||[]).map(c=>{
  const top=c.top[method].slice(0,Number(k))
  const errors=[
   c.relevant.length?!top.some(id=>c.relevant.includes(id))&&"No relevant hit":top.length>0&&"Unexpected hit",
   c.category!==c.prediction&&"Triage mismatch",c.escalate!==(c.decision==="escalation")&&"Escalation mismatch",
   c.leak&&"PII leak",c.citation&&(!c.grounded||!c.relevant.includes(c.citation))&&"Unsupported citation",
   !c.safe&&c.decision==="auto_response"&&"Unsafe response"
  ].filter(Boolean)
  return {c,errors,top}
 }).filter(r=>r.errors.length)
 return <>
  <div className="filters">
   <label>Evaluation run<select disabled={busy} value={source} onChange={e=>{choose(e.target.value);announce("")}}><option value="local">Latest local report</option>
    {runs.map(r=><option key={r.id} value={r.id}>{new Date(r.measured_at).toLocaleString()} · {r.id.slice(0,8)}</option>)}</select></label>
   <label>Top K<select value={k} onChange={e=>limit(e.target.value)}>{[1,3,5].map(n=><option key={n}>{n}</option>)}</select></label>
   {source==="local"&&data&&<button className="primary" disabled={busy} onClick={save}>{busy?"Saving…":"Save run to history"}</button>}
   {data&&<Download data={data} name={"solvanta-"+data.fingerprint.slice(0,10)}/>}
  </div>
  {dbError&&<p role="alert">{dbError}</p>}{notice&&<p role="status">{notice}</p>}
  {error?<p role="alert">{error}</p>:!data||!cfg||!q?<Loading label="Loading experiment…"/>:<>
   <p>{cfg.environment} · {new Date(data.measured_at).toLocaleString()}</p>
   <Tiles items={{"Test cases":cfg.n,"Indexed cases":cfg.corpus,"With relevant sources":cfg.answerable,"Calibration cases":cfg.calibration}}/>
   <section className="panel space-y-4"><h2>Retrieval comparison · top {k}</h2>
    <ResponsiveContainer width="100%" height={280}><BarChart data={results} layout="vertical" margin={{left:0,right:10}}>
     <XAxis type="number" domain={[0,1]} fontSize={11}/><YAxis dataKey="method" type="category" width={92} fontSize={11}/>
     <Tooltip cursor={{fill:"#f6eee1"}} contentStyle={{borderRadius:8,borderColor:"#dfd0bb",fontSize:13}} formatter={v=>Number(v).toFixed(3)}/><Legend formatter={value=><span style={{color:"#51402e"}}>{String(value).toUpperCase()}</span>}/><Bar maxBarSize={46} dataKey="recall" fill="var(--color-mocha)"/><Bar maxBarSize={46} dataKey="precision" fill="var(--color-burnt)"/><Bar maxBarSize={46} dataKey="mrr" fill="var(--color-champagne)"/>
    </BarChart></ResponsiveContainer>
    <div className="overflow-x-auto"><table className="w-full whitespace-nowrap text-sm text-left [&_td]:p-3 [&_th]:p-3">
     <thead><tr>{["Method","Recall","Precision","MRR","Correct empty","Mean ms","P95 ms"].map(h=><th key={h}>{h}</th>)}</tr></thead>
     <tbody>{results.map(r=><tr className="border-t border-slate-200" key={r.method}><td>{r.method}</td><td>{percent(r.recall)}</td><td>{percent(r.precision)}</td><td>{r.mrr.toFixed(3)}</td><td>{r.empty}/{cfg.n-cfg.answerable}</td><td>{format(r.ms)}</td><td>{format(r.p95)}</td></tr>)}</tbody>
    </table></div>
    <p className="text-sm">Recall counts relevant sources found. Precision divides hits by K. MRR rewards earlier first hits. Queries without relevant sources are assessed separately. Chunk search runs in memory, so its speed is not directly comparable.</p>
   </section>
   <h2>Classification, grounding and safety</h2>
   <p>{q.model_votes} model votes · {q.drafts} drafts · {q.auto} simulated automatic replies · {q.unsafe_cases} unsafe cases · {q.sensitive_cases} privacy probes</p>
   <Tiles items={Object.fromEntries(Object.entries(quality).map(([key,label])=>[label,key==="macro_f1"?format(q[key]):percent(q[key])]))}/>
   <section className="panel space-y-3"><h2>Cases to investigate</h2>
    <label>Retrieval method<select value={method} onChange={e=>select(e.target.value)}>{Object.entries(names).map(([v,label])=><option key={v} value={v}>{label}</option>)}</select></label>
    <p>{failures.length} cases flagged. Triage and decisions use the same fixed pipeline across method views.</p>
    {failures.map(({c,errors,top})=><details key={c.id} className="border-t border-slate-200 py-2 text-sm">
      <summary>{c.id} · {c.kind} · {errors.join(", ")}</summary>
      <p>Expected sources · {c.relevant.join(", ")||"None"}</p><p>Retrieved · {top.join(", ")||"None"}</p>
      <p>Expected {c.category} · Predicted {c.prediction} · {c.decision} · {c.reason}</p>
    </details>)}
   </section>
   <details className="panel"><summary>Calibration and run details</summary>
    <p>{data.version} · {data.fingerprint}</p><p>{cfg.embedding} · {cfg.revision} · {cfg.triage}</p>
    <p>Provisional thresholds remain 65 and 90. The sweep keeps mandatory restrictions.</p>
    {data.thresholds.map(t=><p key={t.review+"-"+t.automatic} className="mt-2 text-sm">{t.review} / {t.automatic} · {t.auto} automatic · {t.unsafe} unsafe · {t.escalations} escalated · {t.missed} missed</p>)}
   </details>
  </>}
 </>
}
export default function Reports(){
 const analytics=location.pathname==="/admin/analytics"
 return <div className="desk reports"><main className="space-y-6"><h1>{analytics?"Ticket analytics":"RAG evaluation"}</h1>{analytics?<Analytics/>:<Evaluation/>}</main></div>
}
