import {request} from "./tickets"
export type Suggestion={
  status:"draft"|"blocked"|"escalated"|"conflict"|"insufficient"
  issue_summary:string;proposed_steps:string[];source_ticket_ids:string[]
  evidence_explanation:string;limitations:string[];uncertainty:string[]
  next_action:string;method:string;model:string|null;reply:string|null
}
type Match={id:string;source_ticket_id:string;ticket:string;rank:number;score:number;semantic:number|null;
  keyword:number|null;exact:boolean;reasons:string[]}
export type Report={
  revision:string;queues:string[];feedback?:string;resolved?:boolean
  automatic:boolean;events:{kind:string;created_at:string;reason?:string}[]
  triaged:boolean;risk:boolean
  current:null|{id:string;created_at:string;response:Suggestion;matches:Match[]
    assessment?:{score:number;decision:string;points:Record<string,number>;reason:string}}
  history:{id:string;created_at:string;status:Suggestion["status"];method:string}[]
}
export const readDraft=(id:string)=>request<Report>("tickets/"+id+"/suggestions")
export const generateDraft=(id:string)=>request<{id:string;outcome?:string}>("tickets/"+id+"/suggestions","POST")
export async function review(id:string,action:string,expected:string,body="",queue="Manual Review"){
  await request("tickets/"+id+"/suggestions/review","POST",{action,expected,body,queue})
  location.assign("/desk?id="+id)
}
export async function verifyDraft(id:string,draft:string){
  const {current}=await readDraft(id)
  if(!current||current.id!==draft||current.response.status!=="draft"||!current.response.reply)
    throw Error("The draft or its evidence changed. Regenerate before using it.")
  return current.response.reply
}
