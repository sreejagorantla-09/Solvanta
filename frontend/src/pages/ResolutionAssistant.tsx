import {useEffect,useState} from "react"
import {generateDraft,readDraft,verifyDraft,review,type Report} from "../services/suggestions"
import {getEvidence} from "../services/retrieval"
import type {Evidence} from "../services/knowledge"

const labels={draft:"Draft for review",conflict:"Conflicting evidence",escalated:"Human escalation",
  blocked:"Review needed",insufficient:"Insufficient evidence"}

export default function ResolutionAssistant({id,copy}:{id:string;copy:(text:string,key:string)=>void}){
  const [report,setReport]=useState<Report>()
  const [error,warn]=useState("")
  const [busy,setBusy]=useState("Loading suggestion…")
  const [evidence,show]=useState<Evidence[]>()
  const [notice,setNotice]=useState("")
  const saved=report?.current
  const policy=saved?.assessment
  const [queue,setQueue]=useState("Manual Review")
  const result=saved?.response
  async function run(label:string,fn:()=>Promise<void>){
    setBusy(label);warn("");setNotice("");show(undefined)
    try{await fn()}
    catch(e){warn(e instanceof Error?e.message:"Refresh and try again.")}
    finally{setBusy("")}
  }
  async function load(){setReport(await readDraft(id))}
  useEffect(()=>{void run("Loading suggestion…",load)},[id])
  return <section className="reviewPane my-6 space-y-4 rounded-2xl border border-indigo-200 bg-indigo-50/40 p-4 sm:p-5">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h2 className="text-lg font-bold">AI Resolution Assistant</h2>
      <span className="badge open">Agent only</span>
    </div>
    {report?.risk&&<p role="alert">Active risk or escalation. Routine troubleshooting is blocked.</p>}
    {report&&<div className="space-y-2 text-sm">
      {report.resolved===false&&<p>Customer still needs help. {report.feedback}</p>}
      {report.queues.length ? <>
        <p className="font-bold">Escalated · {report.queues.join(", ")}</p>
        <button disabled={!!busy} onClick={()=>run("Updating…",()=>review(id,"handle",report.revision))}>Mark referrals handled</button>
      </> : <div className="flex flex-wrap items-end gap-2">
        <label>Refer to<select value={queue} onChange={e=>setQueue(e.target.value)}>
          {["Manual Review","Technical Support","Security Team","Billing Support"].map(q=><option key={q}>{q}</option>)}
        </select></label>
        <button disabled={!!busy} onClick={()=>run("Referring…",()=>review(id,"escalate",report.revision,"",queue))}>Escalate</button>
      </div>}
      {report.events.map(e=><p key={e.created_at}>{new Date(e.created_at).toLocaleString()} · {e.kind} {e.reason}</p>)}
      {report.automatic&&<p role="alert">Generating a suggestion can send a pre-approved low-risk answer automatically.</p>}
    </div>}
    {policy&&<div className="rounded-xl bg-white p-4 text-sm">
      <div className="scoreLine"><strong>{policy.decision.replaceAll("_"," ")}</strong>
        {!!Object.keys(policy.points).length&&<span>Provisional score · {policy.score}/100</span>}</div>
      <p>{policy.reason}</p>
      {!!Object.keys(policy.points).length&&<details><summary>Score breakdown</summary><dl>{Object.entries(policy.points).map(([k,v])=><div key={k}><dt>{k.replaceAll("_"," ")}</dt><dd>{v}</dd></div>)}</dl></details>}
    </div>}
    {report&&!report.triaged&&!report.risk&&<p>Analyze this ticket in Ticket triage first, then refresh here.</p>}
    {!saved&&report&&report.history.length>0&&<p>The previous suggestion is outdated. Generate a new assessment.</p>}
    {result&&saved&&<div className="space-y-3 rounded-xl bg-white p-4 text-sm">
      <h3 className="text-base font-bold">{labels[result.status]}</h3>
      {result.status==="draft"&&<><p>{result.issue_summary}</p>
        <strong>Supported step</strong>
        {result.proposed_steps.map(s=><p key={s}>{s}</p>)}</>}
      <p>{result.evidence_explanation}</p>
      {[...result.limitations,...result.uncertainty].filter(s=>s!==result.evidence_explanation).map(s=><p key={s}>{s}</p>)}
      <p className="font-semibold">{result.next_action}</p>
      {result.status==="insufficient"&&policy?.decision==="human_review"&&
        <p>Choose <strong>Request more information</strong> below and write your question. Nothing has been sent.</p>}
      {saved.matches.filter(m=>result.source_ticket_ids.includes(m.source_ticket_id)).map(m=>
        <button key={m.id} disabled={!!busy} onClick={()=>run("Checking source…",async()=>{
          await verifyDraft(id,saved.id);show(await getEvidence(m.ticket))
        })}>View source · {m.source_ticket_id}</button>)}
      {evidence?.map(m=><div key={m.id} className="rounded-lg bg-slate-50 p-3">
        <strong className="capitalize">{m.sequence_no} · {m.speaker}</strong><p>{m.text}</p></div>)}
      {!!saved.matches.length&&<details><summary className="cursor-pointer font-semibold">Retrieval details</summary>
        {saved.matches.map(m=><p className="my-2" key={m.id}>#{m.rank} · {m.source_ticket_id} · {m.score.toFixed(5)} · {m.reasons.join(" · ")}</p>)}
      </details>}
      {result.reply&&result.status==="draft"&&!policy&&<p>Regenerate to apply the new review policy.</p>}
      {result.reply&&result.status==="draft"&&policy?.decision==="human_review"&&<>
        <h4 className="font-semibold">Suggested customer reply</h4>
        <p className="whitespace-pre-wrap rounded-lg bg-slate-50 p-4">{result.reply}</p>
        <p className="text-xs text-slate-600">{result.method} · {result.model||"No model output used"}</p>
        <div className="flex flex-wrap gap-2">
        <button className="primary" disabled={!!busy} onClick={()=>run("Sending…",()=>review(id,"approve",saved.id))}>Approve and send</button>
        <button disabled={!!busy} onClick={()=>run("Rechecking evidence…",async()=>{
          copy(await verifyDraft(id,saved.id),saved.id);setNotice("Copied below. Review before sending.")
        })}>Edit in reply box</button>
        <button disabled={!!busy} onClick={()=>run("Rejecting…",()=>review(id,"reject",saved.id))}>Reject suggestion</button>
        </div>
      </>}
    </div>}
    <div className="flex flex-wrap gap-2">
      <button className="primary" disabled={!!busy||!report||(!report.triaged&&!report.risk)}
        onClick={()=>run("Checking evidence…",async()=>{
          const res=await generateDraft(id)
          if(res.outcome){location.reload();return}
          await load()
        })}>
        {report?.risk?"Check escalation":saved?"Regenerate":"Generate AI suggestion"}
      </button>
      <button disabled={!!busy} onClick={()=>run("Refreshing…",load)}>Refresh suggestion</button>
    </div>
    {error&&<p role="alert">{error}</p>}
    {(busy||notice)&&<p role="status">{busy||notice}</p>}
    {!!report?.history.length&&<details className="text-sm"><summary className="cursor-pointer">Suggestion history</summary>
      {report.history.map(h=><p key={h.id}>{new Date(h.created_at).toLocaleString()} · {labels[h.status]} · {h.method}</p>)}
    </details>}
  </section>
}
