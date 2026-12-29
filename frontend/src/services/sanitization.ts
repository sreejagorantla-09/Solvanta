import { request } from "./tickets"
import { supabase } from "./supabase"
import { apiUrl } from "./api"

export type Stats={total:number; passed:number; blocked:number; pending:number; counts:Record<string,number>}
export type Run={id:string; scope:string; policy_version:string; started_at:string; total:number;
  pending:number; passed:number; skipped:number; failed:number; quarantined:number}
export type Sample={id:string; kind:string; status:string; sanitized_text:string|null}
export type Preview={status:string; text:string|null; counts:Record<string,number>}
export const privacy=<T>(path:string,method="GET")=>request<T>("admin/privacy/"+path,method)

export async function preview(text:string):Promise<Preview>{
  const token=(await supabase?.auth.getSession())?.data.session?.access_token
  if(!token) throw Error("Sign in again.")
  const response=await fetch(apiUrl+"/api/v1/admin/privacy/preview",{
    method:"POST",headers:{Authorization:"Bearer "+token,"Content-Type":"text/plain"},
    body:text,signal:AbortSignal.timeout(120000),cache:"no-store"
  })
  if(!response.ok) throw Error("Preview unavailable. Check the local model and admin session.")
  return response.json()
}
