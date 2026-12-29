import {useId,useRef} from "react"

export function Loading({label}:{label:string}){
  return <div role="status" className="loadingRows">{label}
    {[1,2,3].map(i=><i aria-hidden="true" key={i}/>)}
  </div>
}

export function Confirm({label,description,accept}:{label:string;description:string;accept:()=>void}){
  const modal=useRef<HTMLDialogElement>(null)
  const title=useId()
  return <>
    <button type="button" onClick={()=>modal.current?.showModal()}>{label}</button>
    <dialog className="ticketDialog" ref={modal} aria-labelledby={title} aria-describedby={title+"-body"}>
      <h2 id={title}>{label}?</h2><p id={title+"-body"}>{description}</p>
      <div><button type="button" onClick={()=>modal.current?.close()}>Cancel</button>
        <button className="primary" type="button" onClick={()=>{modal.current?.close();accept()}}>{label}</button>
      </div>
    </dialog>
  </>
}
