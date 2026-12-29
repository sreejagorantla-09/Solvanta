import {useEffect, useRef, useState} from "react"
import {summary, runs, preview, processBatch, type Stats, type Run, type Preview} from "../services/embeddings"
import {supabase} from "../services/supabase"
import "./desk.css"

export default function EmbeddingCenter(){
  const [stats,setStats]=useState<Stats>()
  const [history,setHistory]=useState<Run[]>([])
  const [example,setExample]=useState<Preview>()
  const [error,setError]=useState("")
  const [previewError,setPreviewError]=useState("")
  const [notice,setNotice]=useState("")
  const [busy,setBusy]=useState("load")
  const pause=useRef(false)

  async function load(){
    const [s,h]=await Promise.all([summary(),runs()])
    setStats(s)
    setHistory(h)
  }

  async function work(kind:string,task:()=>Promise<void>){
    if(kind==="preview"){setPreviewError("");setExample(undefined)}
    else{setError("");setNotice("")}
    setBusy(kind)
    try{await task()}
    catch(e){
      const warn=kind==="preview"?setPreviewError:setError
      warn(e instanceof Error?e.message:"Request failed. Refresh before retrying.")
      if(kind!=="preview"){setStats(undefined);setHistory([])}
    }finally{setBusy("")}
  }

  useEffect(()=>{
    const listener=supabase?.auth.onAuthStateChange(event=>{
      if(event==="SIGNED_OUT")location.replace("/login")
    })
    void work("load",load)
    return ()=>{pause.current=true;listener?.data.subscription.unsubscribe()}
  },[])

  async function generate(){
    pause.current=false
    let saved=0
    do{
      const batch=await processBatch()
      if(batch.done)break
      saved+=batch.saved
      setStats(s=>s&&({...s,embedded:s.embedded+batch.saved,pending:Math.max(0,s.pending-batch.saved)}))
    }while(!pause.current)
    await load()
    setNotice((pause.current?"Paused. ":"Finished. ")+saved+" new vectors saved. Unchanged records were skipped.")
  }

  return <div className="desk min-h-screen bg-slate-50 text-slate-900">
    <main className="mx-auto max-w-6xl space-y-6 p-5 sm:py-10">
      <div>
        <p className="text-xs font-bold uppercase tracking-widest text-indigo-700">Administration</p>
        <h1 className="mt-2 text-3xl font-bold">Embedding Center</h1>
        <p className="mt-2 text-slate-600">Generate vectors from verified, sanitized historical problems.</p>
      </div>
      {error&&<p role="alert">{error}</p>}
      {stats&&<div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        {[["Eligible",stats.eligible],["Embedded",stats.embedded],["Pending",stats.pending],
          ["Excluded",stats.historical-stats.eligible]].map(([name,value])=>
          <div key={name} className="panel"><p className="text-sm text-slate-600">{name}</p><strong className="text-3xl">{value}</strong></div>)}
      </div>}
      <section className="panel space-y-4">
        {stats&&<>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-lg font-semibold">{stats.model.split("/").pop()}</h2>
            <span className="badge resolved">{stats.provider} · {stats.dimensions} dimensions</span>
          </div>
          <progress className="w-full accent-indigo-700" aria-label="Records embedded" max={stats.eligible||1} value={stats.embedded}/>
          <p className="text-sm text-slate-600">{stats.embedded} of {stats.eligible} eligible records embedded
            {busy!=="run"&&" · "+(stats.bytes/1024).toFixed(1)+" KiB of vectors"} · Revision {stats.revision.slice(0,10)}</p>
        </>}
        <div className="flex flex-wrap gap-3">
          <button className="primary" disabled={!!busy||!stats?.eligible} onClick={()=>work("run",generate)}>Generate embeddings</button>
          <button disabled={!!busy} onClick={()=>work("load",load)}>Refresh</button>
          {busy==="run"&&<button onClick={()=>{pause.current=true;setNotice("Pausing after this batch…")}}>Pause after batch</button>}
        </div>
        <p role="status">{notice||(busy==="run"?"Processing up to 16 records at a time. Keep this page open.":busy?"Loading…":"")}</p>
      </section>
      <div className="grid items-start gap-5 md:grid-cols-2">
        <section className="panel space-y-4">
          <h2 className="text-xl font-semibold">Compare fictional complaints</h2>
          <p className="text-sm text-slate-600">Higher cosine similarity means closer wording or meaning. It does not establish that a fix will work.</p>
          <button disabled={!!busy} onClick={()=>work("preview",async()=>setExample(await preview()))}>Compare examples</button>
          {previewError&&<p role="alert">{previewError}</p>}
          {example&&<div className="space-y-4">
            <p className="rounded-xl bg-indigo-50 p-4 font-semibold">{example.examples[0]}</p>
            {example.similarity.map((score,i)=><div key={i} className="flex items-center justify-between gap-4">
              <p>{example.examples[i+1]}</p><strong className="text-indigo-700">{score.toFixed(3)}</strong>
            </div>)}
          </div>}
        </section>
        <section className="panel">
          <h2 className="mb-3 text-xl font-semibold">Recent batches</h2>
          {!history.length&&<p className="text-slate-600">{stats?"No batches recorded.":"Waiting for storage."}</p>}
          {history.map(h=><div key={h.id} className="flex flex-wrap justify-between gap-2 border-t border-slate-100 py-3 text-sm">
            <time>{new Date(h.created_at).toLocaleString()}</time>
            <span className={h.failed?"text-red-700":"text-emerald-700"}>{h.saved} saved · {h.failed} failed</span>
          </div>)}
        </section>
      </div>
    </main>
  </div>
}
