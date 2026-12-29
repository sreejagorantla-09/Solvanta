import {useEffect,useState} from "react"
import {request} from "../services/tickets"
import {review} from "../services/suggestions"

type Outcome={revision:string;confirmed:boolean|null;comment?:string;published:boolean;candidate?:Record<string,string>}
export default function ResolutionOutcome({id}:{id:string}){
  const [record,set]=useState<Outcome>()
  const [error,warn]=useState("")
  const [busy,lock]=useState(false)
  useEffect(()=>{request<Outcome>("tickets/"+id+"/suggestions/outcome").then(set).catch(e=>warn(e.message))},[id])
  return <section className="my-5 space-y-3 rounded-xl bg-indigo-50 p-5 text-sm">
    <h3 className="text-lg font-bold">Resolution outcome</h3>
    {record&&<>
      <p>{record.confirmed?"Customer confirmed resolution":"No positive customer confirmation recorded"}</p>
      {record.comment&&<p>Customer feedback · {record.comment}</p>}
      {record.published?<p>Reviewed case saved. Run historical privacy, extraction and embedding jobs in Administration.</p>
      :record.candidate?<>
        <p>Check this sanitized summary for personal details and verify that the step resolved the original issue. The confirmation is recorded as a standardized outcome.</p>
        {Object.entries(record.candidate).map(([key,value])=><p key={key}><strong>{key.replaceAll("_"," ")}</strong> · {value}</p>)}
        <button disabled={busy} onClick={async()=>{
          lock(true)
          try{await review(id,"publish",record.revision)}catch(e){warn((e as Error).message);lock(false)}
        }}>Approve for historical processing</button>
      </>:<p>No eligible case to promote. Only customer-confirmed, supported resolutions can be reviewed for reuse.</p>}
    </>}
    {error&&<p role="alert">{error}</p>}
  </section>
}
