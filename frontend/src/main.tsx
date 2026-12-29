import {lazy,Suspense} from "react"
import {createRoot} from "react-dom/client"
import {BrowserRouter,Routes,Route} from "react-router-dom"
import Portal,{Landing} from "./Portal"
import "@fontsource-variable/inter"
import "./index.css"
import "./pages/desk.css"
import "./portal.css"
import "./desktop.css"

const Account=lazy(()=>import("./Account"))
const Desk=lazy(()=>import("./pages/Desk"))
const Status=lazy(()=>import("./App"))
const Admin=lazy(()=>import("./pages/Administration"))
const Reports=lazy(()=>import("./pages/Reports"))
const tools={
 "/retrieval":lazy(()=>import("./pages/RetrievalLab")),
 "/admin/imports":lazy(()=>import("./pages/Imports")),
 "/admin/privacy":lazy(()=>import("./pages/PrivacyCenter")),
 "/admin/knowledge":lazy(()=>import("./pages/KnowledgeCenter")),
 "/admin/embeddings":lazy(()=>import("./pages/EmbeddingCenter")),
 "/admin/status":Status,"/admin":Admin,"/admin/users":Admin,"/admin/analytics":Reports,"/admin/evaluation":Reports
}
createRoot(document.getElementById("root")!).render(
 <BrowserRouter><Suspense fallback={<p role="status" className="p-10">Loading Solvanta…</p>}><Routes>
  <Route path="/" element={<Landing/>}/>

  {["/login","/register","/account"].map(path=><Route path={path} key={path} element={<div className="authPage"><Account/></div>}/>)}
  <Route path="/desk" element={<Portal path="/desk">{user=><Desk user={user}/>}</Portal>}/>
  {Object.entries(tools).map(([url,Page])=><Route key={url} path={url} element={<Portal key={url} path={url}>{()=><Page/>}</Portal>}/>)}
  <Route path="*" element={<main className="p-10">Page not found. <a className="text-indigo-700" href="/">Return home</a></main>}/>
 </Routes></Suspense></BrowserRouter>
)
