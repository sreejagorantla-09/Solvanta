import {useState,useEffect,type FormEvent} from "react"
import {search,getEvidence,type Hit,type Results} from "../services/retrieval"
import {request,categories,priorities,type Profile} from "../services/tickets"
import type {Evidence} from "../services/knowledge"
import {supabase} from "../services/supabase"
import "./desk.css"

function Result({hit:r}:{hit:Hit}){
  const [messages,show]=useState<Evidence[]>()
  const [error,warn]=useState("")
  const [busy,loading]=useState(false)
  async function inspect(){
    if(messages){show(undefined);return}
    loading(true);warn("")
    try{show(await getEvidence(r.ticket))}
    catch(e){warn(e instanceof Error?e.message:"Could not load evidence.")}
    finally{loading(false)}
  }
  return <article className="panel space-y-4">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <span className="text-sm font-semibold text-indigo-700">#{r.rank} · {r.source_ticket_id}</span>
      <span className="badge resolved">Verified resolution</span>
    </div>
    <div>
      <h3 className="text-xl font-bold">{r.issue}</h3>
      <p className="mt-1 text-sm text-slate-600">{[r.product||"Unknown product",r.product_version||"Unknown version",
        r.operating_system||"Unknown system",...r.error_codes,r.category,r.severity].filter(Boolean).join(" · ")}</p>
    </div>
    <p>{r.symptoms}</p>
    <p><strong>Root cause · </strong>{r.root_cause||"Unknown"}</p>
    {r.hypothesis&&<p><strong>Suggested cause · </strong>{r.hypothesis}</p>}
    <div className="rounded-xl bg-indigo-50 p-4">
      <strong>Historical resolution</strong><p className="mb-3">{r.resolution}</p>
      <strong>Customer confirmation</strong><p>{r.verification}</p>
    </div>
    <div className="flex flex-wrap gap-2">{r.reasons.map(x=><span className="badge" key={x}>{x}</span>)}</div>
    <details className="text-sm">
      <summary className="cursor-pointer font-semibold">Explain ranking · {r.score.toFixed(5)}</summary>
      <p className="my-3">Cosine {r.semantic?.toFixed(3)??"—"} · Keyword {r.keyword?.toFixed(3)??"—"} · Exact code {r.exact?"yes":"no"}</p>
      <p>{Object.entries(r.ranks).map(([k,n])=>k+" #"+n).join(" · ")}</p>
      <p>Each rank adds 1 / (60 + rank). Fusion {r.rrf.toFixed(5)} · Metadata {r.adjustment.toFixed(3)}. Scores indicate relevance, not confidence in a fix.</p>
    </details>
    <button onClick={inspect} disabled={busy}>{messages?"Hide evidence":busy?"Loading…":"View evidence"}</button>
    {error&&<p role="alert">{error}</p>}
    {messages?.map(m=><div key={m.id} className="rounded-xl bg-slate-50 p-4 text-sm">
      <strong className="capitalize">{m.sequence_no} · {m.speaker}</strong><p className="whitespace-pre-wrap">{m.text}</p>
    </div>)}
  </article>
}

export default function RetrievalLab(){
  const [profile,setProfile]=useState<Profile>()
  const [busy,setBusy]=useState(false)
  const [error,warn]=useState("")
  const [data,setData]=useState<Results>()
  useEffect(()=>{
    const sub=supabase?.auth.onAuthStateChange(event=>{if(event==="SIGNED_OUT")location.replace("/login")})
    request<Profile>("auth/me").then(setProfile).catch(e=>warn(e.message))
    return ()=>sub?.data.subscription.unsubscribe()
  },[])
  async function submit(event:FormEvent<HTMLFormElement>){
    event.preventDefault()
    const fields=new FormData(event.currentTarget)
    const query=Object.fromEntries([...fields.entries()].filter(([,v])=>!!v))
    warn("");setBusy(true);setData(undefined)
    try{setData(await search({...query,limit:Number(fields.get("limit")),metadata:fields.has("metadata")}))}
    catch(e){warn(e instanceof Error?e.message:"Search failed. Try again.")}
    finally{setBusy(false)}
  }
  if(!profile||profile.role==="customer")return <main className="p-10">{error||(profile?"Staff access required.":"Checking access…")} <a href="/login">Account</a></main>
  return <div className="desk min-h-screen bg-slate-50 text-slate-900">
    <main className="mx-auto max-w-6xl space-y-5 p-5 sm:py-9">
      <div><p className="text-xs font-bold uppercase tracking-widest text-indigo-700">Support tools</p>
        <h1 className="my-2 text-3xl font-bold">Retrieval Lab</h1>
        <p className="text-slate-600">Search verified historical cases. Review the evidence before applying a fix.</p>
      </div>
      <form className="panel" onSubmit={submit} autoComplete="off" onChange={()=>{setData(undefined);warn("")}}>
        <fieldset className="space-y-4" disabled={busy}>
          <label>Complaint or error code
            <textarea name="text" maxLength={4000} rows={3} placeholder="My application closes right after the startup logo. ERR_504"
              className="mt-2 block w-full rounded-xl border border-slate-300 p-3 font-normal"/>
          </label>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <label>Search method<select name="mode">
              <option value="hybrid">Hybrid</option><option value="semantic">Semantic</option>
              <option value="keyword">Keyword</option><option value="exact">Exact code</option></select></label>
            <label>Results<select name="limit" defaultValue="5">{[3,5,10].map(n=><option key={n} value={n}>Top {n}</option>)}</select></label>
            <label>Required error code<input name="error_code" placeholder="Any" maxLength={80}/></label>
          </div>
          <details><summary className="cursor-pointer text-sm font-semibold text-indigo-700">More filters · exact matches</summary>
            <div className="mt-3 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <label>Product<input name="product" maxLength={120} placeholder="Any"/></label>
              <label>Product version<input name="product_version" maxLength={80} placeholder="Any"/></label>
              <label>Operating system<input name="operating_system" maxLength={120} placeholder="Any"/></label>
              <label>Category<select name="category"><option value="">Any</option>{categories.map(c=><option key={c}>{c}</option>)}</select></label>
              <label>Severity<select name="severity"><option value="">Any</option>{priorities.map(p=><option key={p}>{p}</option>)}</select></label>
            </div>
          </details>
          <div className="flex flex-wrap items-center justify-between gap-4">
            <label className="flex items-center gap-2"><input style={{width:"auto",margin:0}} type="checkbox" name="metadata" defaultChecked/>
              Check product, system and symptom compatibility</label>
            <button className="primary">{busy?"Searching…":"Search knowledge"}</button>
          </div>
        </fieldset>
      </form>
      {error&&<p role="alert">{error}</p>}
      {data&&<section className="space-y-4" aria-live="polite">
        <h2 className="text-xl font-semibold">Historical matches · {data.results.length}</h2>
        {data.warning&&<p role="alert">{data.warning}</p>}
        {!data.results.length&&<p className="panel">No matching verified case. Check the filters or ask for more diagnostic details.</p>}
        {data.results.map(r=><Result key={r.id} hit={r}/>)}
      </section>}
    </main>
  </div>
}
