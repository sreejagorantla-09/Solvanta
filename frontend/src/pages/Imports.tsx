import { useEffect, useState } from "react"
import { supabase } from "../services/supabase"
import { request, type Profile } from "../services/tickets"
import { upload, type Issue, type Preview, type Run, type Stats } from "../services/ingestion"

const base = "admin/ingestion/"
function Issues({rows}:{rows:Issue[]}) {
  return <ul className="mt-3 max-h-48 overflow-y-auto rounded-lg bg-amber-50 text-sm text-amber-950">
    {rows.map(issue=><li key={issue.position} className="p-2">Record {issue.position} · {issue.reason}</li>)}
  </ul>
}

export default function Imports(){
  const [authorized,setAuthorized]=useState(false)
  const [file,setFile]=useState<File>()
  const [preview,setPreview]=useState<Preview>()
  const [stats,setStats]=useState<Stats>()
  const [runs,setRuns]=useState<Run[]>([])
  const [page,setPage]=useState(1)
  const [issues,setIssues]=useState<{id:string; rows:Issue[]}>()
  const [error,setError]=useState("")
  const [notice,setNotice]=useState("")
  const [busy,setBusy]=useState(true)

  async function perform(work:()=>Promise<void>){
    setBusy(true)
    setError("")
    try {await work()}
    catch(e){setError(e instanceof Error?e.message:"Request failed. Check history before retrying.")}
    finally {setBusy(false)}
  }
  async function reload(n:number, recorded=false){
    try {
      const [counts,history]=await Promise.all([
        request<Stats>(base+"summary"),request<Run[]>(base+"runs?limit=10&page="+n)
      ])
      setStats(counts)
      setRuns(history)
      setIssues(undefined)
      setPage(n)
    } catch(e) {
      setStats(undefined)
      setRuns([])
      setPage(1)
      const reason=e instanceof Error ? e.message : "Could not load the dashboard."
      throw Error((recorded ? "Import saved. No need to upload again. " : "") +
        "Dashboard refresh failed. "+reason+" Use Refresh under Import history.")
    }
  }
  useEffect(()=>{
    const listener=supabase?.auth.onAuthStateChange(event=>{
      if(event==="SIGNED_OUT") location.replace("/login")
    })
    void perform(async()=>{
      const profile=await request<Profile>("auth/me")
      if(profile.role!=="admin") throw Error("Sign in with an administrator account.")
      setAuthorized(true)
      await reload(1)
    })
    return ()=>listener?.data.subscription.unsubscribe()
  },[])

  async function showErrors(run:Run){
    if(issues?.id===run.id){setIssues(undefined);return}
    const rows:Issue[]=[]
    for(let n=1;n<=Math.ceil(run.rejected/100);n++)
      rows.push(...await request<Issue[]>(base+"runs/"+run.id+"/errors?limit=100&page="+n))
    setIssues({id:run.id,rows})
  }

  return <div className="desk">
    <main className="mx-auto max-w-6xl px-5 py-10">
      <p className="text-xs font-bold uppercase tracking-widest text-indigo-700">Administration</p>
      <h1 className="mb-6 mt-2 text-3xl font-bold">Historical imports</h1>
      {error && <p role="alert">{error}</p>}
      <p role="status" className="mb-4 text-sm text-emerald-800">{busy?"Working…":notice}</p>
      {authorized && <fieldset disabled={busy} className="min-w-0 space-y-6">
        {stats && <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
          {Object.entries({"Stored tickets":stats.tickets,Messages:stats.messages,"Source verified":stats.verified,Imports:stats.runs}).map(([k,v])=>
            <div className="panel" key={k}><span className="text-sm text-slate-600">{k}</span><strong className="mt-2 block text-3xl">{v}</strong></div>)}
        </div>}
        <section className="panel grid items-start gap-6 md:grid-cols-2">
          <div>
            <h2 className="mb-2 text-xl font-semibold">Import conversations</h2>
            <p className="text-sm text-slate-600">Use synthetic data only. These records have not been anonymized. Matching IDs replace changed conversations.</p>
            <label className="my-4">JSON or CSV · 2 MiB maximum
              <input type="file" aria-label="Choose a JSON or CSV conversation file" accept=".json,.csv" className="file:mr-3 file:cursor-pointer file:font-semibold file:text-indigo-700"
                onChange={e=>{setFile(e.target.files?.[0]);setPreview(undefined);setError("");setNotice("")}}/>
            </label>
            <button disabled={!file} onClick={()=>file && perform(async()=>{
              setPreview(undefined);setNotice("")
              setPreview(await upload<Preview>("validate",file))
            })}>Validate file</button>
          </div>
          <div className="rounded-xl bg-indigo-50 p-5">
            <h3 className="font-semibold">Validation preview</h3>
            {preview ? <>
              <p className="my-3">{preview.valid} valid of {preview.total} · {preview.rejected} rejected</p>
              <p className="mb-3 text-sm">{preview.messages} messages · {preview.verified} marked verified by source</p>
              <Issues rows={preview.errors}/>
              <button className="primary mt-4" onClick={()=>file && perform(async()=>{
                setNotice("")
                const run=await upload<Run>("import",file)
                setPreview(undefined)
                setNotice(`Import recorded. ${run.inserted} inserted, ${run.updated} updated, ${run.skipped} skipped, ${run.rejected} rejected.`)
                await reload(1,true)
              })}>{preview.valid?"Import valid tickets":"Record rejected batch"}</button>
            </>:<p className="mt-3 text-sm">Validate a file to review it before saving any records.</p>}
          </div>
        </section>
        <section className="panel">
          <div className="flex items-center justify-between"><h2 className="text-xl font-semibold">Import history</h2>
            <button onClick={()=>perform(()=>reload(1))}>Refresh</button></div>
          {stats && !runs.length && <p className="py-8 text-center">No imports on this page.</p>}
          {runs.map(run=><article key={run.id} className="mt-4 border-t border-slate-200 pt-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <strong>{run.format.toUpperCase()} · {new Date(run.created_at).toLocaleString()}</strong>
              <span className="text-sm">{run.total} total · {run.inserted} inserted · {run.updated} updated · {run.skipped} skipped</span>
              {run.rejected>0 && <button onClick={()=>perform(()=>showErrors(run))}>{issues?.id===run.id?"Hide errors":run.rejected+" rejected"}</button>}
            </div>
            {issues?.id===run.id && <Issues rows={issues.rows}/>}
          </article>)}
          {(page>1||runs.length===10) && <nav className="mt-5 flex items-center gap-4">
            <button disabled={page===1} onClick={()=>perform(()=>reload(page-1))}>Previous</button>Page {page}
            <button disabled={runs.length<10} onClick={()=>perform(()=>reload(page+1))}>Next</button>
          </nav>}
        </section>
      </fieldset>}
    </main>
  </div>
}
