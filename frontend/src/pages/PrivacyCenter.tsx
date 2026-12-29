import { useEffect, useRef, useState } from "react"
import { privacy, preview, type Stats, type Run, type Sample, type Preview } from "../services/sanitization"
import { supabase } from "../services/supabase"
import { request, type Profile } from "../services/tickets"
import "./desk.css"

function Counts({counts}:{counts:Record<string,number>}){
  return <div className="mt-3 flex flex-wrap gap-2">{Object.entries(counts).map(([label,value])=>
    <span className="badge" key={label}>{label.replaceAll("_"," ")} · {value}</span>)}</div>
}

export default function PrivacyCenter(){
  const [authorized,authorize]=useState(false)
  const [stats,summary]=useState<Stats>()
  const [history,runs]=useState<Run[]>([])
  const [active,progress]=useState<Run>()
  const [busy,setBusy]=useState(true)
  const [error,warn]=useState("")
  const [result,show]=useState<Preview>()
  const [samples,rows]=useState<Sample[]>([])
  const [scope,choose]=useState("historical")
  const [section,view]=useState("quarantine")
  const [page,setPage]=useState(1)
  const [historyPage,setHistoryPage]=useState(1)
  const stop=useRef(false)

  async function work(task:()=>Promise<void>){
    warn(""); setBusy(true)
    try { await task() }
    catch(e){warn(e instanceof Error?e.message:"Request failed. Refresh before retrying.")}
    finally {setBusy(false)}
  }
  async function load(){
    const [s,h]=await Promise.all([privacy<Stats>("summary"),privacy<Run[]>("runs")])
    summary(s); runs(h); setHistoryPage(1); rows([]); setPage(1)
  }
  useEffect(()=>{
    const listener=supabase?.auth.onAuthStateChange(event=>{
      if(event==="SIGNED_OUT") location.replace("/login")
    })
    void work(async()=>{
      if((await request<Profile>("auth/me")).role!=="admin") throw Error("Administrator access required.")
      authorize(true)
      await load()
    })
    return ()=>{stop.current=true;listener?.data.subscription.unsubscribe()}
  },[])

  async function run(existing?:Run){
    stop.current=false
    let current=existing ?? await privacy<Run>("runs?scope="+scope,"POST")
    progress(current)
    while(current.pending && !stop.current){
      current=await privacy<Run>("runs/"+current.id+"/process","POST")
      progress(current)
    }
    await load()
  }
  async function browse(kind:string,n:number){
    const list=await privacy<Sample[]>(kind+"?page="+n)
    view(kind); setPage(n); rows(list)
  }
  return <div className="desk">
    <main className="mx-auto max-w-6xl space-y-6 px-5 py-10">
      <div><p className="text-xs font-bold uppercase tracking-widest text-indigo-700">Administration</p>
        <h1 className="mt-2 text-3xl font-bold">Privacy Center</h1>
        <p className="mt-2 text-slate-600">Check messages and ticket details locally before AI processing.</p></div>
      {error && <p role="alert">{error}</p>}
      {busy && <p role="status">Processing… {active?.pending ? <button onClick={()=>{stop.current=true}}>Pause after batch</button>:null}</p>}
      {active && <div className="panel" role="status">
        <strong>{active.scope} · {active.total-active.pending} of {active.total} checked</strong>
        <progress className="mt-3 w-full accent-indigo-700" max={active.total||1} value={active.total-active.pending}/>
        <p>{active.passed} passed · {active.skipped} skipped · {active.quarantined} quarantined · {active.failed} failed</p>
      </div>}
      {authorized && <fieldset disabled={busy} className="min-w-0 space-y-6">
        {stats && <section className="grid grid-cols-2 gap-3 md:grid-cols-4">
          {Object.entries({Records:stats.total,Passed:stats.passed,Pending:stats.pending,Blocked:stats.blocked}).map(([k,v])=>
            <div key={k} className="panel"><span className="text-sm text-slate-600">{k}</span><strong className="block text-3xl">{v}</strong></div>)}
        </section>}
        <section className="grid items-start gap-5 lg:grid-cols-2">
          <div className="panel space-y-4">
            <h2 className="text-xl font-bold">Process records</h2>
            <p className="text-sm">One record per message and one per ticket for its details. Keep this page open during the run.</p>
            <label>Source<select value={scope} onChange={e=>choose(e.target.value)}>
              <option value="historical">Historical imports</option><option value="live">Live tickets</option></select></label>
            <button className="primary" disabled={!stats} onClick={()=>work(()=>run())}>Run sanitization</button>
            <button className="ml-2" onClick={()=>work(load)}>Refresh</button>
            {stats && <><h3 className="font-semibold">Current detections</h3><Counts counts={stats.counts}/></>}
          </div>
          <form className="panel space-y-4" onSubmit={e=>{
            e.preventDefault()
            const text=String(new FormData(e.currentTarget).get("sample"))
            show(undefined)
            void work(async()=>show(await preview(text)))
          }}>
            <h2 className="text-xl font-bold">Test a fictional example</h2>
            <label>Sample text<textarea name="sample" required rows={4} maxLength={4000} onChange={()=>show(undefined)}
              defaultValue="My name is Mira Example. Email mira@example.com about ERR_504 on Android 14."/></label>
            <button>Preview replacements</button>
            {result && <div className="rounded-xl bg-indigo-50 p-4"><p>{result.text??"Blocked for review"}</p><Counts counts={result.counts}/></div>}
          </form>
        </section>
        <section className="panel space-y-3">
          <h2 className="text-xl font-bold">Processing history</h2>
          {history.map(r=><div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 py-3" key={r.id}>
            <div><strong className="capitalize">{r.scope}</strong> · {new Date(r.started_at).toLocaleString()}
              <p className="text-sm text-slate-600">{r.policy_version} · {r.passed} passed · {r.skipped} skipped · {r.quarantined} quarantined · {r.failed} failed</p></div>
            {r.pending>0 ? <button onClick={()=>work(()=>run(r))}>Resume · {r.pending} left</button> : <span>Finished</span>}
          </div>)}
          {history.length===0 && stats && <p>No runs on this page.</p>}
          {[historyPage-1,historyPage+1].map(n=>(n>0 && (n<historyPage || history.length===20)) &&
            <button key={n} onClick={()=>work(async()=>{runs(await privacy<Run[]>("runs?page="+n));setHistoryPage(n)})}>{n<historyPage?"Previous":"Next"}</button>)}
        </section>
        <section className="panel space-y-3">
          <h2 className="text-xl font-bold">Review</h2>
          <p className="text-sm">Automatic checks can miss sensitive values. Review samples privately. Blocked text stays hidden.</p>
          <button onClick={()=>work(()=>browse("quarantine",1))}>Blocked records</button>
          <button className="ml-2" onClick={()=>work(()=>browse("samples",1))}>Sanitized samples</button>
          {samples.map(s=><article key={s.id} className="rounded-xl bg-slate-50 p-4">
            <strong>{s.kind.replace("_"," ")} · {s.status}</strong>
            <p className="whitespace-pre-wrap">{s.sanitized_text??s.id}</p>
          </article>)}
          {page>1 && <button onClick={()=>work(()=>browse(section,page-1))}>Previous</button>}
          {samples.length===20 && <button onClick={()=>work(()=>browse(section,page+1))}>Next</button>}
        </section>
      </fieldset>}
    </main>
  </div>
}
