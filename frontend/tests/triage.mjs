import {readFileSync} from "node:fs"
import assert from "node:assert/strict"

export async function testTriage({db,root,act,sql,worker}){
  await db.exec("reset role")
  await db.exec(readFileSync(new URL("supabase/migrations/20270102000100_triage.sql",root),"utf8"))
  await act(0)
  const id=await sql("select ticket_command('create',null,$1) result",[JSON.stringify({
    subject:"Startup",description:"Cannot start application",product:"Demo"})])
  const job=(op,s={},p=null)=>sql("select triage_job($1,'v1','test',$2,$3,$4,$5) result",
    [op,id,s.revision,JSON.stringify(p),s.previous])
  const data={privacy:"passed",category:"Application crash",priority:"high",severity:"high",
    queue:"Technical Support",risk_flags:[],escalate:false}
  await db.exec("set request.headers='{}'")
  await assert.rejects(job("source"),{code:"42501"})
  await db.exec(`set request.headers='{"x-privacy-worker":"${worker}"}'`)
  const first=await job("source")
  await job("save",first,data)
  await assert.rejects(job("read"),{code:"42501"})
  await assert.rejects(db.query("select * from triage_assessments"),{code:"42501"})
  await act(1)
  await assert.rejects(job("read"),{code:"42501"})
  const queue=await sql("select to_jsonb(q) result from triage_queue('v1','test') q where id=$1",[id])
  assert.equal(queue.support_queue,"Technical Support")
  assert.equal(queue.recommended_priority,"high")
  assert.ok(!JSON.stringify(queue).includes("Startup"))
  await sql("select ticket_command('claim',$1,'{}') result",[id])
  const second=await job("source")
  await job("accept",second)
  assert.equal((await job("read")).current.decision.action,"accept")
  await assert.rejects(job("accept",second),{code:"PT409"})
  await job("save",second,data)
  const third=await job("source")
  await job("override",third,{category:"Performance",priority:"medium",queue:"Technical Support"})
  assert.equal(await sql("select category result from tickets where id=$1",[id]),"Performance")
  await act(0)
  await sql("select ticket_command('reply',$1,$2) result",[id,JSON.stringify({body:"I was hacked"})])
  await assert.rejects(job("save",third,data),{code:"PT409"})
  const risk={...data,category:"Security",priority:"critical",queue:"Security Team",risk_flags:["Security incident"],escalate:true}
  await job("save",await job("source"),risk)
  await act(1)
  await job("save",await job("source"),risk)
  await assert.rejects(job("override",await job("source"),data),{code:"42501"})
  assert.equal((await job("read")).history.length,4)
  await db.exec("reset role")
  assert.equal(await sql("select count(*)::int result from escalations where ticket_id=$1",[id]),1)
  console.log("PASS triage worker and role guards, queue, acceptance, override, stale input, escalation deduplication")
}
