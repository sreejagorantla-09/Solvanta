import {Loading} from "../Feedback"
import {useEffect,useState} from "react"
import {ArrowRight,Database,Users,Ticket,ShieldAlert} from "lucide-react"
import {request} from "../services/tickets"

type Metrics={users:number;tickets:number;active:number;escalated:number;categories:Record<string,number>
 historical:number;verified:number;embedded:number;extracted:number;runs:number;last_run:string|null}
type Person={id:string;full_name:string|null;email:string|null;role:string;updated_at:string}
type Log={actor_id:string;resource_id:string;action:string;created_at:string}
const base="admin/portal/"
function Directory(){
 const [rows,set]=useState<Person[]>()
 const [logs,history]=useState<Log[]>([])
 const [target,select]=useState<Person>()
 const [page,go]=useState(1)
 const [query,filter]=useState("")
 const [version,reload]=useState(0)
 const [busy,lock]=useState(false)
 const [error,warn]=useState("")
 const [notice,notify]=useState("")
 useEffect(()=>{
   let current=true
   set(undefined);warn("");select(undefined)
   Promise.all([request<Person[]>(base+"users?page="+page+"&"+query),request<Log[]>(base+"history")])
     .then(([data,log])=>{if(current){set(data);history(log)}}).catch(e=>{if(current)warn(e.message)})
   return ()=>{current=false}
 },[page,query,version])
 const next=target?.role==="agent"?"customer":"agent"
 async function save(){
   if(!target||busy)return
   lock(true);warn("");notify("")
   try{
     await request(base+"users/"+target.id,"PATCH",{previous_role:target.role,desired_role:next,expected:target.updated_at})
     notify("Role changed to "+next+".");reload(v=>v+1)
   }catch(e){warn((e as Error).message)}finally{lock(false)}
 }
 return <>
  <p>Changing roles changes ticket access. Administrator accounts are protected.</p>
  <fieldset disabled={busy} className="min-w-0 space-y-4">
   <form className="filters" onSubmit={e=>{
     e.preventDefault();const f=new FormData(e.currentTarget)
     filter(new URLSearchParams({term:String(f.get("term")),role:String(f.get("role"))}).toString())
     go(1);reload(v=>v+1);notify("")
   }}>
    <label>Search users<input name="term" maxLength={120} placeholder="Name, email or ID"/></label>
    <label>Role<select name="role"><option value="">All roles</option>{["customer","agent","admin"].map(v=><option key={v}>{v}</option>)}</select></label>
    <button>Search</button>
   </form>
   {error&&<p role="alert">{error}</p>}{notice&&<p role="status">{notice}</p>}
   {target&&<section className="panel space-y-3" role="region" aria-label="Confirm role change">
    <strong>Change {target.email||target.id} from {target.role} to {next}?</strong>
    <p>{next==="agent"?"This grants access to the support queue, assigned conversations and sanitized evidence.":"This removes agent access and enables customer ticket submission."} Existing ticket ownership stays unchanged.</p>
    <button className="primary" onClick={save}>{busy?"Saving…":"Confirm role change"}</button> <button onClick={()=>select(undefined)}>Cancel</button>
   </section>}
   <div className="panel directory divide-y divide-slate-100"><div className="userRow directoryHead"><span>Account</span><span>Role</span><span>Access</span></div>
    {!rows&&!error&&<Loading label="Loading users…"/>}
    {rows?.length===0&&<p>No matching users.</p>}
    {rows?.slice(0,20).map(p=><div key={p.id} className="userRow">
     <div className="min-w-40 flex-1"><strong>{p.full_name||p.email||"User"}</strong><div className="text-xs text-slate-600">{p.full_name&&p.email} <details><summary>User ID</summary>{p.id}</details></div></div>
     <span className="badge">{p.role}</span>
     {p.role==="admin"?<span className="text-sm text-slate-600">Protected</span>:<button onClick={()=>{select(p);warn("");notify("");window.scrollTo(0,0)}}>Change role</button>}
    </div>)}
   </div>
   <div className="flex items-center gap-4"><button disabled={page===1} onClick={()=>go(page-1)}>Previous</button>Page {page}
    <button disabled={!rows||rows.length<=20} onClick={()=>go(page+1)}>Next</button></div>
  </fieldset>
  <details className="panel text-sm"><summary>Recent role changes</summary>
   {logs.length===0&&rows&&<p>No role changes recorded.</p>}
   {logs.map(l=><p className="mt-3" key={l.created_at+l.resource_id}>{new Date(l.created_at).toLocaleString()} · {l.action} · User {l.resource_id} · Changed by {l.actor_id}</p>)}
  </details>
 </>
}

export default function Administration(){
 const page=location.pathname.split("/")[2]||"overview"
 const [m,set]=useState<Metrics>()
 const [error,warn]=useState("")
 useEffect(()=>{if(page!=="users")request<Metrics>(base+"overview").then(set).catch(e=>warn(e.message))},[page])
 const titles:Record<string,string>={overview:"Administration",users:"User management"}
 return <div className="desk"><main className="space-y-6">
  <h1>{titles[page]}</h1>
  {page==="users"?<Directory/>:error?<p role="alert">{error}</p>:!m?<Loading label="Loading workspace…"/>:<>
   <p className="text-sm text-slate-600">Live database totals include demonstration records.</p>
    <div className="metrics">{[
     {name:"Users",n:m.users,Icon:Users},{name:"All tickets",n:m.tickets,Icon:Ticket},
     {name:"Open referrals",n:m.escalated,Icon:ShieldAlert},{name:"Verified cases",n:m.verified,Icon:Database}
    ].map(({name,n,Icon})=><div className="panel" key={name}><Icon/><span>{name}</span><strong>{n}</strong></div>)}</div>
    <section className="panel space-y-4">
      <h2>Knowledge processing</h2>
      {([["Historical tickets",m.historical,"imports"],["Extracted records",m.extracted,"knowledge"],["Source-verified knowledge",m.verified,"knowledge"],["Stored verified embeddings",m.embedded,"embeddings"]] as const).map(([label,n,url])=>
       <a key={label} className="pipelineRow" href={"/admin/"+url}><span>{label}</span>
        <progress max={Math.max(1,m.historical)} value={n} aria-label={label}/><strong>{n}</strong><ArrowRight size={17}/></a>)}
      <a href="/admin/privacy" className="inline-block text-sm font-semibold text-indigo-700">Review privacy checks →</a>
    </section>
    <section className="panel flex flex-wrap justify-between gap-4 text-indigo-700 font-semibold">
     <a href="/admin/analytics">Ticket analytics · {m.active} active →</a>
     <a href="/admin/evaluation">RAG evaluation · {m.runs} saved {m.runs===1?"run":"runs"} →</a>
    </section>
  </>}
 </main></div>
}
