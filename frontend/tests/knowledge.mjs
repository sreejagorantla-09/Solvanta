import {execFileSync} from "node:child_process"
import {fileURLToPath} from "node:url"
import {readFileSync} from "node:fs"
import assert from "node:assert/strict"

export async function knowledgeTest({db,root,act,sql,worker}){
  const py=process.platform==="win32"?".venv/Scripts/python.exe":".venv/bin/python"
  const python=(script,rows)=>JSON.parse(execFileSync(fileURLToPath(new URL("backend/"+py,root)),
    ["-X","utf8","-c","import sys,json\nrows=json.load(sys.stdin)\n"+script],
    {cwd:new URL("backend/",root),input:JSON.stringify(rows),maxBuffer:8e6}))
  await db.exec("reset role")
  await db.exec(readFileSync(new URL("supabase/migrations/20261230000100_knowledge.sql",root),"utf8"))
  const call=(action,batch=null,ticket=null,policy="test")=>sql(
    "select knowledge_job($1,$2,'v1',$3,1,'all',$4) result",[action,policy,JSON.stringify(batch),ticket])
  await act(2)
  await db.exec("set request.headers='{}'")
  await assert.rejects(call("list"),{code:"42501"})
  await db.exec(`set request.headers='{"x-privacy-worker":"${worker}"}'`)
  for (const i of [0,1]){
    await act(i)
    await assert.rejects(call("next"),{code:"42501"})
    await assert.rejects(db.query("select * from knowledge_records"),{code:"42501"})
  }
  await act(2)
  assert.equal((await call("list")).eligible,0)
  await db.exec("reset role")
  const inputs=(await db.query("select id,body from solvanta_private.privacy_sources where scope='historical'")).rows
  const clean=python("from app.rag.sanitization.pipeline import sanitize\nprint(json.dumps([{**sanitize(r['body']), 'id':r['id']} for r in rows]))",inputs)
  assert.ok(clean.every(r=>r.status==="passed"))
  await db.query(`insert into sanitized_records(historical_ticket_id,historical_message_id,source_fingerprint,
    policy_version,sanitized_text,status,entity_counts)
    select case when s.kind='history' then s.id end,case when s.kind='history_message' then s.id end,
    s.fingerprint,'test',r.text,'passed','{}' from jsonb_to_recordset($1) r(id uuid,text text)
    join solvanta_private.privacy_sources s on s.id=r.id
    on conflict(kind,source_id) do update set sanitized_text=excluded.sanitized_text,status='passed'`,[JSON.stringify(clean)])
  await act(2)
  const all=[]
  for(let i=0;i<10;i++){
    const rows=await call("next")
    const batch=python("from app.services.knowledge import extract\nprint(json.dumps(list(map(extract,rows))))",rows)
    assert.equal(await call("save",batch),20)
    all.push(...batch)
  }
  const report=await call("list")
  console.log("Extracted",report.extracted,"Verified",report.verified,"Hypotheses",all.filter(r=>r.hypothesis).length)
  assert.equal(report.extracted,200)
  assert.equal(report.verified,160)
  assert.equal((await call("next")).length,0)
  assert.equal((await call("list",null,null,"changed")).extracted,0)
  const key=report.records[0].source_ticket_id
  const messages=await call("evidence",null,key)
  assert.ok(messages.length>=6)
  await db.exec("reset role")
  assert.equal(await sql("select count(*)::int result from knowledge_records k join historical_tickets h on h.id=k.source_ticket_id where k.is_verified<>h.source_verified"),0)
  if(process.argv.includes("--embeddings")){
    const {embeddingTest}=await import("./embeddings.mjs")
    await embeddingTest({db,root,act,sql,worker,python})
  }
  await db.query("update sanitized_records set status='quarantined',sanitized_text=null where historical_message_id=$1",[messages[0].id])
  await act(2)
  assert.equal((await call("list")).extracted,199)
  assert.equal(await call("evidence",null,key),null)
  console.log("PASS knowledge extraction, worker and admin guards, rerun, stale policy, blocked evidence")
}
