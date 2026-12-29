import {useEffect,useState} from "react"
import {request,categories,priorities} from "../services/tickets"

type Choice={priority:string;category:string}
type Prediction=Choice & {
  severity:string;queue:string;model:string;confidence:string;review:boolean;escalate:boolean
  risk_flags:string[];reasons:string[];core_problem:string;technical:Record<string,string>
  vote:{category:string;severity:string}|null
}
type Decision=Choice & {action:string;queue:string}
type Analysis={
  current?:{id:string;revision:string;prediction:Prediction;decision:Decision|null}
  history:(Choice & {id:string;created_at:string;decision:Decision|null})[]
}

export default function TriagePanel({id,done}:{id:string;done:boolean}){
  const path="tickets/"+id+"/triage"
  const [data,setData]=useState<Analysis>()
  const [busy,setBusy]=useState(true)
  const [error,warn]=useState("")
  const [edit,setEdit]=useState(false)
  const [notice,setNotice]=useState("")
  async function run(action:"read"|"analyze"|"review",correction?:Choice){
    setBusy(true);warn("");setNotice("")
    try{
      if(action==="analyze")await request(path,"POST")
      if(action==="review"){
        await request(path+"/review","POST",{assessment:data?.current?.id,revision:data?.current?.revision,correction})
        location.reload()
        return
      }
      setData(await request<Analysis>(path));setEdit(false)
      if(action==="analyze")setNotice("Assessment saved for review.")
    }catch(e){warn(e instanceof Error?e.message:"Refresh to retry.");setData(undefined)}
    finally{setBusy(false)}
  }
  useEffect(()=>{void run("read")},[id])
  const current=data?.current
  const p=current?.prediction
  return <section className="space-y-3 border-t border-slate-200 pt-5 text-sm">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h2 className="text-base font-bold">Ticket triage</h2>
      {p&&<span className="badge">{p.model==="rules"?"Rules only":"Local AI + rules"}</span>}
    </div>
    {error&&<p role="alert">{error}</p>}
    {busy?<p role="status">Checking assessment…</p>:notice&&<p role="status">{notice}</p>}
    {data&&!p&&<p>No current assessment. Refresh after automatic processing or analyze this ticket.</p>}
    {p&&<>
      {p.escalate&&<p role="alert">Human escalation recorded · {p.queue}</p>}
      {!!p.risk_flags.length&&<p className="font-semibold text-red-800">{p.risk_flags.join(" · ")}</p>}
      <p className="rounded-xl bg-indigo-50 p-3">{p.core_problem}</p>
      <dl className="grid grid-cols-2 gap-2">
        {Object.entries({"Suggested category":p.category,Severity:p.severity,"Suggested priority":p.priority,
          Queue:p.queue,Evidence:p.confidence}).map(([k,v])=>
          <div key={k} className="contents"><dt>{k}</dt><dd className="text-right font-semibold">{v}</dd></div>)}
      </dl>
      <details>
        <summary className="cursor-pointer font-semibold">Evidence and technical details</summary>
        {Object.entries(p.technical).map(([k,v])=><p key={k}>{k.replaceAll("_"," ")} · {v}</p>)}
        {p.vote&&<p>Model vote · {p.vote.category} · {p.vote.severity}</p>}
        <ul className="my-2 list-disc pl-5">{p.reasons.map(s=><li key={s}>{s}</li>)}</ul>
        <p>{p.model} · Evidence levels are provisional.</p>
      </details>
      {current?.decision?<p className="rounded-lg bg-emerald-50 p-3">Reviewed · {current.decision.category} · {current.decision.priority} · {current.decision.queue}</p>:
        !done&&<>
          <p>{p.review?"Human review required. ":""}Accepting applies the category and priority. Assignment stays unchanged.</p>
          <div className="flex flex-wrap gap-2">
            <button className="primary" disabled={busy} onClick={()=>run("review")}>Accept triage</button>
            {!p.escalate&&<button disabled={busy} onClick={()=>setEdit(!edit)}>{edit?"Cancel":"Override"}</button>}
          </div>
          {edit&&<form className="grid gap-2" onSubmit={e=>{
            e.preventDefault()
            const fields=new FormData(e.currentTarget)
            void run("review",{category:String(fields.get("category")),priority:String(fields.get("priority"))})
          }}>
            <label>Corrected category<select name="category" defaultValue={p.category}>{categories.map(c=><option key={c}>{c}</option>)}</select></label>
            <label>Corrected priority<select name="priority" defaultValue={p.priority}>{priorities.map(c=><option key={c}>{c}</option>)}</select></label>
            <button disabled={busy}>Save correction</button>
          </form>}
        </>}
    </>}
    <div className="flex flex-wrap gap-2">
      {!done&&<button disabled={busy} onClick={()=>run("analyze")}>{p?"Reanalyze":"Analyze ticket"}</button>}
      <button disabled={busy} onClick={()=>run("read")}>Refresh triage</button>
    </div>
    {!!data?.history.length&&<details><summary className="cursor-pointer font-semibold">Assessment history</summary>
      {data.history.map(h=><p key={h.id} className="mt-2 border-t border-slate-100 py-2">
        {new Date(h.created_at).toLocaleString()} · {h.category} · {h.priority}
        {h.decision?" → "+h.decision.action+" · "+h.decision.category+" · "+h.decision.priority:" · Unreviewed"}</p>)}
    </details>}
  </section>
}
