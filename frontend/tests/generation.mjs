import {readFileSync} from "node:fs"
import assert from "node:assert/strict"

export async function generationTest({db,root,act,sql,worker,python}){
  for(const f of ["20270101000100_retrieval","20270102000100_triage","20270103000100_generation"]){
    if(f.endsWith("retrieval")&&process.argv.includes("--retrieval"))continue
    if(f.endsWith("triage")&&process.argv.includes("--triage"))continue
    await db.exec(readFileSync(new URL("supabase/migrations/"+f+".sql",root),"utf8"))
  }
  await act(0)
  const ticket=await sql("select ticket_command('create',null,$1) result",[JSON.stringify({
    subject:"Crash at startup",description:"ConnectHub 2.4 on Android 14 closes at launch ERR_504",
    product:"ConnectHub",product_version:"2.4",operating_system:"Android 14",error_code:"ERR_504"})])
  const job=(op,revision=null,response=null,hits=[])=>sql(
    "select suggestion_job($1,'test','v1','tri','gen',$2,$3,$4,$5) result",
    [op,ticket,revision,JSON.stringify(response),JSON.stringify(hits)])
  await assert.rejects(job("source"),{code:"42501"})
  await act(1)
  await assert.rejects(job("source"),{code:"42501"})
  await sql("select ticket_command('claim',$1,'{}') result",[ticket])
  await db.exec("set request.headers='{}'")
  await assert.rejects(job("read"),{code:"42501"})
  await db.exec(`set request.headers='{"x-privacy-worker":"${worker}"}'`)
  assert.equal((await job("read")).triaged,false)
  const tri=await sql("select triage_job('source','test','tri',$1) result",[ticket])
  await sql("select triage_job('save','test','tri',$1,$2,$3) result",[ticket,tri.revision,JSON.stringify({
    privacy:"passed",risk_flags:[],escalate:false,review:false,priority:"high",severity:"high",
    category:"Application crash",queue:"Technical Support"})])
  await sql("select ticket_command('edit',$1,$2) result",[ticket,JSON.stringify({priority:"high",category:"Application crash"})])
  const snap=await job("source")
  const ctx=python("from app.rag.generation.pipeline import context\nprint(json.dumps(context(rows)))",snap)
  const a=ctx.args
  const matches=await sql("select retrieval_job('search','test','v1','MiniLM','r1',$1,$2,$3,$4) result",
    [a.query_text,a.query_vector,a.codes,JSON.stringify(a.filters)])
  assert.equal(matches.rows.length,1)
  const row=matches.rows[0]
  assert.equal(row.source_ticket_id,"HIST-0048")
  const evidence=await sql("select retrieval_job('evidence','test','v1',ticket=>$1) result",[row.ticket])
  const [reply,hit]=python(`from app.rag.generation.pipeline import candidates,compose
ctx,items,ev=rows
best=candidates(ctx,items)
print(json.dumps([compose(ctx,best,ev).model_dump(),best]))`,[ctx,matches.rows,evidence])
  console.log("generation",reply.status,reply.method,reply.evidence_explanation)
  assert.equal(reply.status,"draft")
  assert.equal(reply.method,"constrained local AI")
  assert.deepEqual(reply.source_ticket_ids,["HIST-0048"])
  await assert.rejects(job("save",snap.revision,{...reply,source_ticket_ids:["FAKE"]},[hit]),{code:"22023"})
  await job("save",snap.revision,reply,[hit])
  const saved=await job("read")
  assert.equal(saved.current.response.reply,reply.reply)
  assert.equal(saved.current.matches.length,1)
  await db.exec("reset role")
  await db.exec(readFileSync(new URL("supabase/migrations/20270104000100_resolution.sql",root),"utf8"))
  await act(1)
  const resolve=(op,expected=null,data={},assessment=null,hits=[])=>sql(
    "select resolution_job($1,'test','v1','tri','gen',$2,$3,$4,$5,$6) result",
    [op,ticket,expected,JSON.stringify(data),JSON.stringify(hits),JSON.stringify(assessment)])
  await assert.rejects(job("read"),{code:"42501"})
  await db.exec("begin")
  await resolve("save",snap.revision,{status:"insufficient",next_action:"Ask for the app version."},
    {decision:"human_review",reason:"Agent clarification required",score:0,eligible:false})
  const question=await resolve("read")
  assert.equal(question.current.response.next_action,"Ask for the app version.")
  assert.equal(question.current.response.reply,undefined)
  assert.deepEqual(question.queues,[])
  await assert.rejects(resolve("approve",question.current.id),{code:"PT409"})
  await db.exec("rollback")
  const score={decision:"human_review",score:95}
  await resolve("save",snap.revision,reply,score,[hit])
  const current=(await resolve("read")).current
  assert.equal(current.assessment.score,95)
  await act(0)
  await assert.rejects(resolve("approve",current.id),{code:"42501"})
  await act(1)
  await db.exec("begin")
  await resolve("approve",current.id)
  await act(0)
  await sql("select ticket_command('feedback',$1,$2) result",[ticket,JSON.stringify({resolved:true,comment:"Worked"})])
  await act(1)
  const outcome=await resolve("outcome")
  assert.equal(outcome.comment,"Worked")
  assert.equal(outcome.candidate,reply.reply)
  const clean=python("from app.rag.generation.decision import publication\nprint(json.dumps(publication(rows)))",outcome)
  assert.equal(clean.step,reply.proposed_steps[0])
  await resolve("publish",outcome.revision,clean)
  assert.equal((await resolve("outcome")).published,true)
  await sql("select ticket_command('reopen',$1,'{}') result",[ticket])
  await db.exec("reset role")
  assert.equal(await sql("select source_verified result from historical_tickets where origin_resolution is not null"),false)
  await db.exec("rollback")
  await act(1)
  await db.exec("begin")
  await resolve("reject",current.id)
  await assert.rejects(resolve("approve",current.id),{code:"PT409"})
  await db.exec("rollback;begin")
  await resolve("approve",current.id)
  await assert.rejects(resolve("approve",current.id),{code:"PT409"})
  await db.exec("rollback;begin")
  await resolve("save",snap.revision,{status:"insufficient"},{decision:"escalation"})
  const flagged=await resolve("read")
  assert.deepEqual(flagged.queues,["Manual Review"])
  assert.equal(await sql("select support_queue result from open_referrals() where id=$1",[ticket]),"Manual Review")
  await resolve("handle",flagged.revision)
    assert.equal(await sql("select count(*)::int result from open_referrals() where id=$1",[ticket]),0)
  await db.exec("rollback")
  await db.exec("begin")
  for(const action of ["manual","request"]){
    const revision=(await resolve("read")).revision
    await resolve(action,revision,{body:"Please provide more details."})
    await act(0)
    await sql("select ticket_command('feedback',$1,$2) result",[ticket,JSON.stringify({resolved:false,comment:"Still broken"})])
    await act(1)
    assert.equal((await resolve("read")).feedback,"Still broken")
  }
  await db.exec("rollback;begin")
  await resolve("edit",current.id,{body:"Please check the approved patch."})
  assert.equal((await resolve("read")).events[0].kind,"edit")
  await db.exec("rollback;begin;reset role")
  const low=await sql("select to_jsonb(k) result from knowledge_records k join historical_tickets h on h.id=k.source_ticket_id where h.source_id='HIST-0146'")
  await act(0)
  const demo=await sql("select ticket_command('create',null,$1) result",[JSON.stringify({
    subject:"Dashboard lag",description:"Scrolling the dashboard takes seconds.",
    product:"CloudVault",product_version:"2.4",operating_system:"iOS 17",error_code:"SLOW_7"})])
  await act(1)
  await sql("select ticket_command('claim',$1,'{}') result",[demo])
  const src=await sql("select triage_job('source','test','tri',$1) result",[demo])
  await sql("select triage_job('save','test','tri',$1,$2,$3) result",[demo,src.revision,JSON.stringify({
    privacy:"passed",risk_flags:[],escalate:false,review:false,priority:"medium",severity:"medium",
    confidence:"Strong",category:"Performance",queue:"Technical Support"})])
  const autoSnap=await sql("select resolution_job('source','test','v1','tri','gen',$1) result",[demo])
  assert.equal(autoSnap.first_contact,true)
  const automatic={...reply,source_ticket_ids:["HIST-0146"],proposed_steps:[low.resolution],
    reply:"Hello, please filter the report to this month. Let us know whether this resolves the issue."}
  const sent=await sql("select resolution_job('save','test','v1','tri','gen',$1,$2,$3,$4,$5) result",
    [demo,autoSnap.revision,JSON.stringify(automatic),JSON.stringify([{...hit,id:low.id,source_ticket_id:"HIST-0146"}]),
     JSON.stringify({decision:"auto_response",score:95,eligible:true})])
  assert.equal(sent.outcome,"auto")
  await act(0)
  assert.equal(await sql("select status result from tickets where id=$1",[demo]),"awaiting_customer")
  assert.equal(await sql("select body result from ticket_messages where ticket_id=$1 and body=$2",[demo,automatic.reply]),automatic.reply)
  await db.exec("rollback")
  console.log("PASS referral, approval, replay protection, edit, manual, feedback, promotion, withdrawal, controlled auto delivery")
  await db.exec("reset role;begin")
  await db.query("update knowledge_records set is_verified=false where id=$1",[hit.id])
  await act(1)
  assert.equal((await resolve("read")).current,null)
  await assert.rejects(resolve("approve",current.id),{code:"PT409"})
  await db.exec("rollback;reset role")
  await act(0)
  await sql("select ticket_command('reply',$1,$2) result",[ticket,JSON.stringify({body:"It returned."})])
  await act(1)
  assert.equal((await resolve("read")).current,null)
  await assert.rejects(resolve("save",snap.revision,reply,score,[hit]),{code:"PT409"})
  await db.exec("reset role")
  console.log("PASS private draft, exact citation, access control, changed ticket and withdrawn knowledge")
}
