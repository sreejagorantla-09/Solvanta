import {Confirm,Loading} from "../Feedback"
import { useEffect, useRef, useState } from "react"
import TriagePanel from "./TriagePanel"
import ResolutionAssistant from "./ResolutionAssistant"
import {review} from "../services/suggestions"
import ResolutionOutcome from "./ResolutionOutcome"
import { categories, priorities, request, type Message, type Ticket, type Profile } from "../services/tickets"
import { type Act, date, fields, format, page, Pager } from "./Desk"

const moves:Record<string,string[]> = {
  open:["in_progress"], in_progress:["awaiting_customer","resolved"],
  awaiting_customer:["in_progress","resolved"], resolved:["closed"], closed:[],
}

export default function Thread({id,user,act}:{id:string; user:Profile; act:Act}) {
  const path="tickets/"+encodeURIComponent(id)
  const [ticket,setTicket]=useState<Ticket>()
  const [messages,setMessages]=useState<Message[]>([])
  const [error,setError]=useState("")
  const [reply,setReply]=useState("")
  const [comment,setComment]=useState("")
  const [mode,setMode]=useState("reply")
  const editor=useRef<HTMLTextAreaElement>(null)
  const [draft,setDraft]=useState("")
  const [replyError,setReplyError]=useState("")
  const [checking,setChecking]=useState(false)
  function copy(text:string,key:string){
    if(!editor.current || editor.current.disabled || editor.current.value.trim())
      throw Error("The reply box must be available and empty. Your edits were preserved.")
    setReply(text);setDraft(key);setReplyError("");setMode("reply")
  }
  async function send(){
    setChecking(true);setReplyError("")
    try{
      if(draft)return await review(id,"edit",draft,reply)
      if(agent&&mode!=="reply")return await review(id,mode,ticket!.updated_at,reply)
      await act(path+"/messages","POST",{body:reply})
    }catch(e){setReplyError(e instanceof Error?e.message:"Could not check the draft.")}
    finally{setChecking(false)}
  }
  useEffect(()=>{
    if(!/^[a-f0-9-]{36}$/i.test(id)) {setError("Invalid ticket address");return}
    Promise.all([request<Ticket>(path),request<Message[]>(path+"/messages?page="+page)])
      .then(([t,m])=>{setMessages(m);setTicket(t)})
      .catch(e=>setError(e.message))
  },[path,id])
  if(error) return <p role="alert">{error}</p>
  if(!ticket) return <Loading label="Loading conversation…"/>
  const agent=user.role==="agent"
  const done=["closed","resolved"].includes(ticket.status)
  return <div className="conversationGrid">
    <section className="panel min-w-0">
      <div className="flex items-center justify-between text-sm font-semibold">SOL-{ticket.reference}
        <span className={"badge "+ticket.status}>{format(ticket.status)}</span>
      </div>
      <h2 className="my-5 text-2xl font-bold">{ticket.subject}</h2>
      {messages.map(m=><article key={m.id} className={"mb-4 rounded-xl p-4 "+(m.author_id===user.id?"bg-indigo-50":"bg-slate-50")}>
        <p className="mb-2 text-sm text-slate-600"><strong>{m.author_id===user.id?"You":agent?"Customer":"Support agent"}</strong> · {date(m.created_at)}</p>
        <p className="whitespace-pre-wrap">{m.body}</p>
      </article>)}
      {(page>1 || messages.length===20) && <p className="text-sm">Page 1 contains the latest replies. Next shows older messages.</p>}
      <Pager count={messages.length}/>
      {agent&&!done&&<ResolutionAssistant id={id} copy={copy}/>}
      {agent&&done&&<ResolutionOutcome id={id}/>}
      {!done && <form onSubmit={e=>{e.preventDefault();void send()}}>
        {agent&&!draft&&<label>Message type<select value={mode} onChange={e=>setMode(e.target.value)}>
          <option value="reply">Reply</option><option value="request">Request more information</option>
          <option value="manual">Manual resolution</option>
        </select></label>}
        <label>Reply<textarea ref={editor} required name="body" maxLength={20000} rows={4} placeholder="Add to the conversation"
          value={reply} disabled={checking} onChange={e=>{setReply(e.target.value);if(!e.target.value)setDraft("")}}/></label>
        {replyError&&<p role="alert">{replyError} Clear the reply to start over.</p>}
        <button disabled={checking} className="primary mt-3">{checking?"Sending…":draft?"Approve and send edited reply":mode==="manual"?"Send manual resolution":mode==="request"?"Send information request":"Send reply"}</button>
      </form>}
    </section>
    <aside className="panel ticketDetails grid gap-4">
      <h2 className="font-bold">Ticket details</h2>
      {Object.entries({Product:ticket.product,Version:ticket.product_version,System:ticket.operating_system,Error:ticket.error_code,Category:ticket.category,Priority:ticket.priority}).map(([key,value])=>
        <div key={key} className="flex justify-between gap-4 text-sm"><span className="text-slate-600">{key}</span><strong>{value||"—"}</strong></div>)}
      {agent&&<TriagePanel id={id} done={done}/>}
      {agent && !done && <form className="grid gap-3" onSubmit={e=>{e.preventDefault();void act(path,"PATCH",fields(e))}}>
        <label>Change priority<select name="priority" defaultValue={ticket.priority}>{priorities.map(v=><option key={v}>{v}</option>)}</select></label>
        <label>Change category<select name="category" defaultValue={ticket.category}>{categories.map(v=><option key={v}>{v}</option>)}</select></label>
        <button>Save changes</button>
      </form>}
      {agent && moves[ticket.status].map(status=>status==="closed"?<Confirm key={status} label="Close ticket" description={"Close SOL-"+ticket.reference+" and keep its conversation available for reopening."} accept={()=>void act(path+"/status","PATCH",{status})}/>:<button key={status} onClick={()=>act(path+"/status","PATCH",{status})}>
        {status==="resolved"?"Verify resolution":"Set "+format(status)}</button>)}
      {!agent && ticket.status==="awaiting_customer" && <>
        <label>Feedback (optional)<textarea rows={3} maxLength={1000} value={comment} onChange={e=>setComment(e.target.value)}/></label>
        <button className="primary" onClick={()=>act(path+"/feedback","POST",{resolved:true,comment})}>Confirm resolution</button>
        <button onClick={()=>act(path+"/feedback","POST",{resolved:false,comment})}>Still need help</button>
      </>}
      {!agent && ticket.status==="resolved" && <p role="status" className="rounded-xl bg-emerald-50 p-4 text-emerald-900">
        This ticket is resolved. Reopen it if you still need help.
      </p>}
      {done && <button onClick={()=>act(path+"/reopen","POST")}>Reopen ticket</button>}
      {!agent && ticket.status==="closed" && !ticket.archived_at && <Confirm label="Archive ticket" description={"SOL-"+ticket.reference+" will move to Archive. Its messages will remain available there."} accept={()=>void act(path,"DELETE")}/>}
    </aside>
  </div>
}
