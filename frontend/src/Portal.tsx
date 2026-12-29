import {useState,useEffect,type ReactNode} from "react"
import {Activity,Archive,ArrowRight,BookOpen,Boxes,ChartColumn,CheckCheck,CircleUserRound,FileUp,FlaskConical,Inbox,LayoutDashboard,LogOut,Menu,PlusCircle,Search,ShieldCheck,ShieldAlert,Users,X,type LucideIcon} from "lucide-react"
import {supabase} from "./services/supabase"
import {request,type Profile} from "./services/tickets"

type Item=[string,string,LucideIcon]
const admin:Item[]=[
 ["/admin","Overview",LayoutDashboard],["/admin/users","User management",Users],
 ["/admin/imports","Historical imports",FileUp],["/admin/privacy","Privacy Center",ShieldCheck],
 ["/admin/knowledge","Knowledge base",BookOpen],["/admin/embeddings","Embedding Center",Boxes],
 ["/retrieval","Retrieval Lab",Search],["/admin/analytics","Analytics",ChartColumn],
 ["/admin/evaluation","RAG evaluation",FlaskConical],["/admin/status","System status",Activity]]
const agent:Item[]=[["/desk","Overview",LayoutDashboard],["/desk?view=list","Assigned to me",Inbox],
 ["/desk?view=queue","Unassigned",Users],["/desk?view=referrals","My escalations",ShieldAlert],
 ["/desk?view=resolved","Resolved tickets",CheckCheck],["/retrieval","Retrieval Lab",Search]]
const customer:Item[]=[["/desk","Overview",LayoutDashboard],["/desk?view=new","Submit ticket",PlusCircle],
 ["/desk?view=list","My tickets",Inbox],["/desk?view=resolved","Resolved tickets",CheckCheck],
 ["/desk?view=archive","Archive",Archive]]
export function Brand({compact=false}:{compact?:boolean}){
 return <a href="/" className="brand"><img src={compact?"/solvanta-light.svg":"/solvanta.svg"} alt="Solvanta" /></a>
}
// Use the registered route so alternate casing or a trailing slash cannot change access.
export default function Portal({path,children}:{path:string;children:(p:Profile)=>ReactNode}){
 const [user,set]=useState<Profile>()
 const [error,warn]=useState("")
 const [open,toggle]=useState(false)
 useEffect(()=>{
   if(!supabase){
     location.replace("/login")
     return
   }
   let active=true
   const listener=supabase.auth.onAuthStateChange((_,s)=>{
     if(!s){
       const view = new URLSearchParams(location.search).get("view")
       location.replace(path==="/desk" && (view==="new" || view==="list") ? "/login?view="+view : "/login")
     }
     if(s&&user&&s.user.id!==user.id)location.reload()
   })
   if(!user)request<Profile>("auth/me").then(p=>{
     if(!active)return
     const home=p.role==="admin"?"/admin":"/desk"
     const newTicket=new URLSearchParams(location.search).get("view")==="new"
     const allowed=path==="/desk" ? p.role==="customer" || (p.role==="agent" && !newTicket)
       : path==="/retrieval" ? p.role==="admin" || p.role==="agent"
       : p.role==="admin"
     if(!allowed)location.replace(home)
     else set(p)
   }).catch(e=>warn(e.message))
   return ()=>{active=false;listener.data.subscription.unsubscribe()}
 },[user,path])
 if(!user)return <main className="p-10 text-center" role="status">{error||"Checking your account…"} {error&&<a href="/account">Open account</a>}</main>
 const role=user.role
 const items=role==="admin"?admin:role==="agent"?agent:customer
 const params=new URLSearchParams(location.search)
 const view=params.has("id")?"list":params.get("view")
 const current=path==="/desk"&&view&&view!=="dashboard"?path+"?view="+view:path
 const label=role==="admin"?"Administration":role==="agent"?"Agent workspace":"Customer portal"
 const title=params.has("id")?"Conversation":items.find(i=>i[0]===current)?.[1]||label
 document.title=title+" · Solvanta"
 return <div className="workspace" onKeyDown={e=>{if(e.key==="Escape")toggle(false)}}>
   <a href="#workspace" className="skip">Skip navigation</a>
   <aside className="rail">
    <div className="railLogo"><Brand compact/><button aria-expanded={open} aria-controls="railMenu" aria-label="Toggle navigation" onClick={()=>toggle(!open)}>{open?<X/>:<Menu/>}</button></div>
    <div id="railMenu" className={open?"expanded":""}>
     <nav aria-label={label}><small>{label}</small>
       {items.map(([url,name,Icon])=><a key={url} href={url} aria-current={current===url?"page":undefined}><Icon/>{name}</a>)}
     </nav>
     <nav aria-label="Account">

      <a href="/account"><CircleUserRound/>My account</a>
      <button onClick={async()=>{const out=await supabase?.auth.signOut({scope:"local"});if(out?.error)warn("Sign out failed. Please retry.")}}><LogOut/>Sign out</button>
     </nav>
    </div>
   </aside>
   <div className="stage" id="workspace" tabIndex={-1}>
     <header className="toolbar"><span>{label} <b>/</b> <strong>{title}</strong></span>
       <a href="/account"><span>{user.full_name||role}</span><i>{(user.full_name||role)[0].toUpperCase()}</i></a>
     </header>
     {error&&<p role="alert">{error}</p>}
     {children(user)}
   </div>
 </div>
}

export function Landing(){
 const [role,setRole]=useState<Profile["role"]>()
 useEffect(()=>{
   let revision=0
   const listener=supabase?.auth.onAuthStateChange((_,session)=>{
     const current=++revision
     setRole(undefined)
     if(!session)return
     // Defer the profile request until Supabase releases its auth lock.
     queueMicrotask(()=>{
       if(current!==revision)return
       request<Profile>("auth/me").then(profile=>{
         if(current===revision && profile.id===session.user.id)setRole(profile.role)
       }).catch(()=>{if(current===revision)setRole(undefined)})
     })
   })
   return ()=>{revision++;listener?.data.subscription.unsubscribe()}
 },[])
 return <div className="publicPage">
  <header><Brand/><nav aria-label="Support navigation"><a className="cta" href={role==="admin"?"/admin":role?"/desk":"/login"}>{role?"Dashboard":"Sign in"} <ArrowRight size={16}/></a></nav></header>
  <main className="hero">
   <section>
    <span className="eyebrow">Solvanta support</span>
    <h1>How can we<br/><em>help you?</em></h1>
    <p>Tell us what went wrong. Track replies, try a suggested fix and let us know if you need more help.</p>
    {role==="customer"&&<div className="actions"><a className="cta" href="/desk?view=new">Submit a ticket <ArrowRight size={18}/></a><a href="/desk?view=list">View my tickets</a></div>}
    {!role&&<p className="signup">New to Solvanta? <a href="/register">Create an account</a></p>}
   </section>
   <section className="example" aria-label="Example support conversation">
    <div><small>Example ticket &nbsp; / &nbsp; SOL-1042</small><span><CheckCheck size={15}/> Resolved</span></div>
    <h2>App closes at startup</h2><p>ConnectHub · Android 14</p>
    <ol>
      <li><b aria-hidden="true">JD</b><div><strong>Jamie</strong><time>9:12 AM</time><p>After yesterday’s update, the app closes as soon as the logo appears.</p></div></li>
      <li><b aria-hidden="true"><CircleUserRound size={18}/></b><div><strong>Support</strong><time>9:24 AM</time><p>We’ve released a fix for Android 14. Could you install the latest update and try again?</p></div></li>
      <li><b aria-hidden="true">JD</b><div><strong>Jamie</strong><time>9:31 AM</time><p>That worked. I’m back in, thanks!</p></div></li>
    </ol>
   </section>
  </main>
 </div>
}
