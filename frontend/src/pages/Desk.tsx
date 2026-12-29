import {Loading} from "../Feedback"
import { lazy, Suspense, useEffect, useState, type FormEvent } from "react"
import { request, categories, priorities, states, type Profile, type Ticket, type QueueItem, type Summary } from "../services/tickets"
import {Inbox,Activity,Clock3,CheckCheck} from "lucide-react"
const Thread=lazy(()=>import("./Thread"))

const params = new URLSearchParams(location.search)
const view = params.get("view") || "dashboard"
const id = params.get("id")
export const page = Math.max(1, Number(params.get("page")) || 1)
export const format = (value:string) => value?.replaceAll("_"," ")
export const date = (value:string) => new Date(value).toLocaleString(undefined,{dateStyle:"medium",timeStyle:"short"})
export const fields = (event:FormEvent<HTMLFormElement>) => Object.fromEntries(new FormData(event.currentTarget))
export type Act = (path:string, method:string, data?:object, redirect?:boolean)=>Promise<void>

export function Pager({count}:{count:number}) {
  function href(n:number) {
    const next = new URLSearchParams(params)
    next.set("page", String(n))
    return "?" + next
  }
  if (page===1 && count<20) return null
  return <nav className="flex justify-between py-4 text-indigo-700">
    {page>1 && <a href={href(page-1)}>← Previous</a>} Page {page}
    {count===20 && <a href={href(page+1)}>Next →</a>}
  </nav>
}

function NewTicket({act}:{act:Act}) {
  return <form className="ticketForm panel grid gap-5 sm:grid-cols-2" onSubmit={e=>{
    e.preventDefault()
    void act("tickets","POST",fields(e),true)
  }}>
    <label className="sm:col-span-2">Subject<input required maxLength={200} name="subject" placeholder="Summarize the problem"/></label>
    <label>Product<input name="product" placeholder="e.g. TaskFlow" required maxLength={120}/></label>
    <label>Version (optional)<input name="product_version" placeholder="e.g. 2.4" maxLength={80}/></label>
    <label>Operating system (optional)<input name="operating_system" placeholder="e.g. Windows 11" maxLength={120}/></label>
    <label>Error code (optional)<input name="error_code" placeholder="As shown in the app" maxLength={80}/></label>
    <label className="sm:col-span-2">Description<textarea required rows={6} maxLength={20000} name="description" placeholder="What happened? What did you expect?"/></label>
    <p className="sm:col-span-2 text-sm text-slate-600">Use fictional examples during testing. Leave out passwords and personal information.</p>
    <a href="/desk" className="py-3">Cancel</a><button className="primary">Submit ticket</button>
  </form>
}

function List({agent,act}:{agent:boolean;act:Act}) {
  const dashboard = view==="dashboard"
  const queue = view==="queue"
  const referrals = view==="referrals"&&agent
  const [rows,setRows] = useState<(Ticket|QueueItem)[]>()
  const [summary,setSummary] = useState<Summary>()
  const [error,setError] = useState("")
  useEffect(()=>{
    const query = new URLSearchParams({page:String(page),limit:dashboard?"5":"20"})
    for(const key of ["priority","status","category","search"]) {
      const value=params.get(key)
      if(value && !dashboard && !queue) query.set(key,value)
    }
    if(view==="resolved")query.set("status","resolved")
    if(view==="archive") query.set("archived","true")
    const endpoint=referrals?"tickets/referrals":queue?"tickets/queue":"tickets"
    let active=true
    Promise.all([
      dashboard ? request<Summary>("tickets/summary") : undefined,
      request<(Ticket|QueueItem)[]>(endpoint+"?"+query),
    ]).then(([totals,tickets])=>{
      if(active){setSummary(totals);setRows(tickets)}
    }).catch(e=>{if(active)setError(e.message)})
    return ()=>{active=false}
  },[dashboard,queue,referrals])
  if(error) return <p role="alert">{error}</p>
  return <>
    {summary && <div className="metrics deskMetrics">
      {Object.entries({Total:summary.total,Active:summary.active,"Awaiting customer":summary.waiting,"Resolved or closed":summary.resolved}).map(([label,n],i)=>{
        const Icon=[Inbox,Activity,Clock3,CheckCheck][i]
        return <div className="panel" key={label}><Icon/><span>{label}</span><strong>{n}</strong></div>})}
    </div>}
    {dashboard && <div className="listTitle"><h2>Recently updated</h2><a href="/desk?view=list">{agent?"All assigned tickets":"All my tickets"} →</a></div>}
    {!dashboard && !queue && !referrals && <form className="filters ticketFilters">
      <input type="hidden" name="view" value={view}/>
      <label>Find tickets<input name="search" maxLength={100} placeholder="Subject or SOL-1003" defaultValue={params.get("search")||""}/></label>
      {Object.entries({status:states,priority:priorities,category:categories}).filter(([k])=>view!=="resolved"||k!=="status").map(([key,values])=>
        <label className="capitalize" key={key}>{key}<select name={key} defaultValue={params.get(key) || ""}>
          <option value="">All</option>{values.map(v=><option key={v} value={v}>{format(v)}</option>)}
        </select></label>)}
      <button>Apply filters</button>{["search","priority","category","status"].some(k=>params.get(k))&&<a href={"/desk?view="+view}>Clear filters</a>}
    </form>}
    <div className="panel ticketList divide-y divide-slate-100">
      {!rows ? <Loading label="Loading tickets…"/> : !rows.length ? <p className="py-8 text-center text-slate-600">{dashboard && !agent ? "No tickets yet. Submit your first support request above." : queue?"No tickets are waiting for assignment.":referrals?"You have no active referrals.":view==="archive"?"Archived tickets will appear here.":dashboard?"No assigned tickets yet. Check Unassigned for new requests.":"No tickets match this view."}</p> :
      rows.map(t=><div key={t.id} className="ticketRow flex flex-wrap items-center justify-between gap-4 py-4">
        <div className="min-w-0 flex-1">
          <p className="ticketMeta">SOL-{t.reference} <span data-priority={t.priority}>{t.priority}</span></p>
          {queue&&<p className={t.escalated?"font-semibold text-red-800":"text-sm"}>
            {t.escalated?"Escalated · ":""}{t.support_queue?t.support_queue+" · Suggested "+t.recommended_priority:"Awaiting triage"}
          </p>}
          {"subject" in t && <a className="my-1 block font-semibold hover:underline" href={"/desk?id="+t.id}>{t.subject}</a>}
          <p className="text-sm text-slate-500">{"updated_at" in t ? t.category+" · "+date(t.updated_at) : date(t.created_at)}</p>
        </div>
        {referrals ? <a href={"/desk?id="+t.id}>{t.support_queue} · Open ticket</a> :
        "status" in t ? <span className={"badge "+t.status}>{format(t.status)}</span> :
          <button onClick={()=>act("tickets/"+t.id+"/assignment","PATCH",undefined,true)}>Assign to me</button>}
      </div>)}
    </div>
    {!dashboard && rows && <Pager count={rows.length}/>}
  </>
}

export default function Desk({user}:{user:Profile}) {
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState("")
  const act:Act=async(path,method,data,redirect)=>{
    if(busy) return
    setBusy(true)
    setError("")
    try {
      const result=await request<{id:string}>(path,method,data)
      sessionStorage.setItem("ticketNotice",method==="DELETE"?"Ticket archived.":redirect?(method==="PATCH"?"Ticket assigned to you.":"Ticket submitted."):"Changes saved.")
      location.assign(method==="DELETE"?"/desk?view=archive":"/desk?id="+result.id)
    } catch(e) {
      setError(e instanceof Error?e.message:"Request failed")
      setBusy(false)
      window.scrollTo(0,0)
    }
  }
  const [notice,dismiss]=useState(()=>sessionStorage.getItem("ticketNotice"))
  useEffect(()=>{sessionStorage.removeItem("ticketNotice")},[])
  if(!user || user.role==="admin") return <main className="p-10 text-center">{error || (user?"Use a customer or agent account.":"Checking your profile…")} <a href="/login">Account</a></main>
  const agent=user.role==="agent"
  const links:Record<string,string>={dashboard:"Overview",resolved:"Resolved tickets",list:agent?"Assigned to me":"My tickets",...(agent?{queue:"Unassigned",referrals:"My escalations"}:{archive:"Archive"})}
  const title=id?"Conversation":view==="new"?"Submit a ticket":links[view]
  return <div className="desk">
    <main>
      {id&&<a className="mb-4 inline-block text-sm font-semibold text-indigo-700" href="/desk?view=list">← {agent?"Assigned to me":"My tickets"}</a>}
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-3xl font-bold tracking-tight">{title}</h1>
        {!agent && view!=="new" && <a className="primary" href="/desk?view=new">+ New ticket</a>}
      </div>
      {notice && !busy && !error && <div className="deskNotice" role="status">{notice}<button aria-label="Dismiss notification" onClick={()=>dismiss(null)}>×</button></div>}
      {error && <p role="alert">{error}</p>}
      {busy && <p role="status">Saving…</p>}
      <fieldset disabled={busy} className="min-w-0">
        {id ? <Suspense fallback={<p>Loading conversation…</p>}><Thread id={id} user={user} act={act}/></Suspense> : view==="new" && !agent ? <NewTicket act={act}/> : <List agent={agent} act={act}/>}
      </fieldset>
    </main>
  </div>
}
