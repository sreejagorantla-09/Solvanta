import { apiUrl } from "./api"
import { supabase } from "./supabase"

export type Issue = {position:number; reason:string}
export type Preview = {total:number; valid:number; rejected:number; verified:number; messages:number; errors:Issue[]}
export type Run = {id:string; created_at:string; format:string; total:number; inserted:number; updated:number; skipped:number; rejected:number}
export type Stats = {tickets:number; messages:number; verified:number; runs:number}

export async function upload<T>(action:"validate"|"import", file:File):Promise<T> {
  const suffix = file.name.split(".").pop()?.toLowerCase()
  if(suffix!=="json" && suffix!=="csv") throw Error("Select a JSON or CSV file.")
  if(file.size>2097152) throw Error("Choose a file under 2 MiB.")
  const token=(await supabase?.auth.getSession())?.data.session?.access_token
  if(!token) throw Error("Sign in again.")
  const response=await fetch(apiUrl+"/api/v1/admin/ingestion/"+action,{
    method:"POST", body:file, signal:AbortSignal.timeout(60000),
    headers:{Authorization:"Bearer "+token, "Content-Type":suffix==="csv"?"text/csv":"application/json"}
  })
  if(!response.ok){
    const problem=await response.json().catch(()=>null)
    throw Error(typeof problem?.detail==="string"?problem.detail:"Upload failed. Check import history before retrying.")
  }
  return response.json()
}
