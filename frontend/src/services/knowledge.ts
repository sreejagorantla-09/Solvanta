import { request } from "./tickets"

export type Entry = {
  source_ticket_id:string; issue:string; symptoms:string|null; product:string; product_version:string
  operating_system:string; category:string; severity:string; error_codes:string[]; is_verified:boolean
  hypothesis:string|null; root_cause:string|null; proposal:string|null; resolution:string|null
  verification:string|null; failed_attempts:string[]; provenance:Record<string,string[]>
}
export type Evidence = {id:string; sequence_no:number; speaker:string; text:string}
export type Report = {
  total:number; eligible:number; extracted:number; verified:number; matches:number; records:Entry[]
  history:{created_at:string; action:string}[]
}
export const report=(page:number,status:string)=>request<Report>("admin/knowledge/records?page="+page+"&status="+status)
export const evidence=(id:string)=>request<Evidence[]>("admin/knowledge/records/"+id)
export const processBatch=()=>request<{saved:number;done:boolean}>("admin/knowledge/process","POST")
