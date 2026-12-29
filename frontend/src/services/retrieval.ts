import {request} from "./tickets"
import type {Entry,Evidence} from "./knowledge"

export type Hit = Pick<Entry,"source_ticket_id"|"issue"|"symptoms"|"product"|"product_version"|
  "operating_system"|"category"|"severity"|"error_codes"|"root_cause"|"hypothesis"|"resolution"|"verification"> & {
  id:string;ticket:string;rank:number;score:number;rrf:number;adjustment:number
  semantic:number|null;keyword:number|null;exact:boolean;ranks:Record<string,number>;reasons:string[]
}
export type Results={results:Hit[];warning:string|null;eligible:number}
export const search=(query:object)=>request<Results>("retrieval/search","POST",query)
export const getEvidence=(ticket:string)=>request<Evidence[]>("retrieval/evidence/"+ticket)
