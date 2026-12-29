import { apiUrl } from "./api"
import { supabase } from "./supabase"

export const categories = ["Authentication","Payment","Application crash","Network","Notifications","Performance","General inquiry","Security","Other"]
export const priorities = ["low","medium","high","critical"]
export const states = ["open","in_progress","awaiting_customer","resolved","closed"]
export type Profile = { id: string; role: "agent" | "customer" | "admin";full_name?:string|null }
export type Summary = { total:number; active:number; waiting:number; resolved:number }
export type QueueItem = { id:string; reference:number; priority:string; created_at:string
  support_queue?:string;recommended_priority?:string;escalated?:boolean }
export type Ticket = QueueItem & {
  subject:string; status:string; product:string; category:string; updated_at:string
  operating_system?:string; product_version?:string; error_code?:string; archived_at?:string
}
export type Message = { id:string; author_id:string; body:string; created_at:string }

export async function request<T>(path:string, method="GET", data?:object):Promise<T> {
  const token = (await supabase?.auth.getSession())?.data.session?.access_token
  if (!token) throw Error("Please sign in to continue.")
  const send = () => fetch(apiUrl+"/api/v1/"+path, {
    method, cache:"no-store", signal:AbortSignal.timeout(path.startsWith("admin/")||path.includes("/triage")||path.includes("/suggestions") ? 120000 : 15000),
    headers:{ Authorization:"Bearer "+token, ...(data ? {"Content-Type":"application/json"} : {}) },
    body:data ? JSON.stringify(data) : undefined,
  })
  let res = await send()
  // Retry a temporary read failure once. Never replay a write.
  if (method === "GET" && res.status === 503 && path.startsWith("admin/ingestion/")) {
    await new Promise(resolve => setTimeout(resolve, 800))
    res = await send()
  }
  if (!res.ok) {
    const problem = await res.json().catch(()=>null)
    throw Error(typeof problem?.detail==="string" ? problem.detail : "Check your entries and try again.")
  }
  return res.json()
}
