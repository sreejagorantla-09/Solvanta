import { useEffect, useRef, useState } from "react"
import { evidence, processBatch, report, type Entry, type Evidence, type Report } from "../services/knowledge"
import { supabase } from "../services/supabase"
import "./desk.css"

function RecordView({entry:r}:{entry:Entry}) {
  const [messages,setMessages]=useState<Evidence[]>()
  const [loading,setLoading]=useState(false)
  const [error,setError]=useState("")
  async function inspect(){
    if(messages){setMessages(undefined);return}
    setLoading(true)
    setError("")
    try{setMessages(await evidence(r.source_ticket_id))}
    catch(e){setError(e instanceof Error?e.message:"Could not read evidence.")}
    finally{setLoading(false)}
  }
  const fields=[
    ["Symptoms",r.symptoms],["Root cause",r.root_cause],["Suggested cause",r.hypothesis],
    ["Failed attempts",r.failed_attempts.join(" • ")],["Unconfirmed proposal",r.proposal],
    ["Resolution",r.resolution],["Customer confirmation",r.verification]
  ]
  return <details className="border-b border-slate-200 py-4">
    <summary className="cursor-pointer">
      <span className={"badge float-right "+(r.is_verified?"resolved":"in_progress")}>{r.is_verified?"Verified":"Unverified"}</span>
      <strong>{r.issue}</strong>
      <span className="mt-1 block text-sm text-slate-600">{[r.product,r.product_version,r.operating_system,...r.error_codes,r.category,r.severity].filter(Boolean).join(" · ")}</span>
    </summary>
    <dl className="my-5 grid gap-3 text-sm sm:grid-cols-[12rem_1fr]">
      {fields.map(([label,value])=><div className="contents" key={label}>
        <dt className="font-semibold">{label}</dt><dd>{value||"No evidence recorded"}</dd>
      </div>)}
    </dl>
    <p className="mb-3 text-xs text-slate-500">Source ticket · {r.source_ticket_id}</p>
    <button disabled={loading} onClick={inspect}>{messages?"Hide evidence":loading?"Loading…":"View evidence"}</button>
    {error&&<p role="alert">{error}</p>}
    {messages?.map(m=><article key={m.id} className="mt-3 rounded-xl bg-slate-50 p-4 text-sm">
      <strong className="capitalize">{m.sequence_no} · {m.speaker}</strong>
      {Object.entries(r.provenance).filter(([,ids])=>ids.includes(m.id)).map(([field])=>
        <span key={field} className="badge ml-2">{field.replaceAll("_"," ")}</span>)}
      <p className="mt-2 whitespace-pre-wrap">{m.text}</p>
    </article>)}
  </details>
}

export default function KnowledgeCenter(){
  const [data,setData]=useState<Report>()
  const [page,setPage]=useState(1)
  const [filter,setFilter]=useState("all")
  const [busy,setBusy]=useState(true)
  const [processing,setProcessing]=useState(false)
  const [notice,setNotice]=useState("")
  const [error,setError]=useState("")
  const pause=useRef(false)

  async function load(n=page,status=filter){
    const result=await report(n,status)
    setData(result);setPage(n);setFilter(status)
  }
  async function work(task:()=>Promise<void>){
    setBusy(true);setError("");setNotice("")
    try{await task()}
    catch(e){setData(undefined);setError(e instanceof Error?e.message:"Refresh and try again.")}
    finally{setBusy(false);setProcessing(false)}
  }
  useEffect(()=>{
    const listener=supabase?.auth.onAuthStateChange(event=>{
      if(event==="SIGNED_OUT")location.replace("/login")
    })
    void work(()=>load(1,"all"))
    return ()=>{pause.current=true;listener?.data.subscription.unsubscribe()}
  },[])

  async function run(){
    pause.current=false
    setProcessing(true)
    let saved=0
    do{
      const result=await processBatch()
      saved+=result.saved
      setNotice(saved+" records saved. Keep this page open.")
      if(result.done)break
    }while(!pause.current)
    await load(1,filter)
    setNotice((pause.current?"Paused. ":"Finished. ")+saved+" records saved. Unchanged records were skipped.")
  }
  return <div className="desk min-h-screen bg-slate-50 text-slate-900">
    <main className="mx-auto max-w-6xl space-y-5 p-5 sm:py-10">
      <p className="text-xs font-bold uppercase tracking-widest text-indigo-700">Administration</p>
      <h1 className="text-3xl font-bold">Knowledge Center</h1>
      <p>Review historical conversations and the evidence behind each resolution.</p>
      {error&&<p role="alert">{error}</p>}
      {data&&<div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {[["Historical tickets",data.total],["Ready for extraction",data.eligible-data.extracted],["Extracted",data.extracted],["Verified",data.verified]].map(([label,value])=>
          <div key={label} className="panel"><p className="text-sm text-slate-600">{label}</p><strong className="text-3xl">{value}</strong></div>)}
      </div>}
      {data&&data.total>data.eligible&&<p className="rounded-xl bg-amber-50 p-4">{data.total-data.eligible} threads need privacy checks. <a className="underline" href="/admin/privacy">Open Privacy Center</a></p>}
      <div className="flex flex-wrap items-center gap-3">
        <button className="primary" disabled={busy||!data?.eligible} onClick={()=>work(run)}>Extract knowledge</button>
        <button disabled={busy} onClick={()=>work(()=>load(1))}>Refresh</button>
        {processing&&<button onClick={()=>{pause.current=true}}>Pause after batch</button>}
        <span role="status">{notice||(busy?"Loading…":"")}</span>
      </div>
      {data&&<section className="panel">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-xl font-semibold">Knowledge records · {data.matches}</h2>
          <select className="max-w-48" aria-label="Verification status" disabled={busy} value={filter}
            onChange={e=>work(()=>load(1,e.target.value))}>
            <option value="all">All records</option><option value="verified">Verified</option><option value="unverified">Unverified</option>
          </select>
        </div>
        {!data.matches&&<p className="py-6 text-slate-600">No records in this view.</p>}
        {data.records.map(r=><RecordView key={r.source_ticket_id} entry={r}/>)}
        <div className="mt-4 flex items-center justify-between">
          <button disabled={busy||page===1} onClick={()=>work(()=>load(page-1))}>Previous</button>
          <span>Page {page}</span>
          <button disabled={busy||page*15>=data.matches} onClick={()=>work(()=>load(page+1))}>Next</button>
        </div>
      </section>}
      {data&&data.history.length>0&&<details className="panel">
        <summary className="cursor-pointer font-semibold">Recent extraction batches</summary>
        {data.history.map((h,i)=><p className="mt-3 text-sm" key={i}>{new Date(h.created_at).toLocaleString()} · {h.action.split(".").pop()} records saved</p>)}
      </details>}
    </main>
  </div>
}
