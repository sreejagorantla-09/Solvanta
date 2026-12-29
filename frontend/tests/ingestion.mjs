import { PGlite } from "@electric-sql/pglite"
import { execFileSync } from "node:child_process"
import { fileURLToPath } from "node:url"
import { readFileSync } from "node:fs"
import assert from "node:assert/strict"

const db=new PGlite(process.argv.includes("--embeddings") ?
  {extensions:{vector:(await import("@electric-sql/pglite-pgvector")).vector}} : {})
const root=new URL("../../",import.meta.url)
const accounts=["customer","agent","admin"]
const uid=i=>"00000000-0000-4000-8000-00000000000"+i
const act=i=>db.exec(`set role authenticated; set test.uid='${uid(i)}'`)
const sql=async(q,p=[])=> (await db.query(q,p)).rows[0]?.result
function parse(name){
  const py=process.platform==="win32"?".venv/Scripts/python.exe":".venv/bin/python"
  const script=`from app.rag.ingestion.pipeline import prepare
from pathlib import Path
import json,sys
p=Path('../data/synthetic')/sys.argv[1]
report,records=prepare(p.read_bytes(),p.suffix[1:])
print(json.dumps([records,report.model_dump()['errors']]))`
  return JSON.parse(execFileSync(fileURLToPath(new URL("backend/"+py,root)),["-c",script,name],{cwd:new URL("backend/",root)}))
}
const load=(format,[data,errors])=>sql("select import_history($1,$2,$3) as result",[format,JSON.stringify(data),JSON.stringify(errors)])
const summary=()=>sql("select ingestion_summary() as result")
try {
  await db.exec(`create role anon; create role authenticated; create schema auth;
    create table auth.users(id uuid primary key);
    create function auth.uid() returns uuid language sql as $$ select current_setting('test.uid')::uuid $$;
    grant usage on schema auth to authenticated;`)
  for(const file of ["20261225000100_foundation","20261227000100_ticket_management","20261228000100_historical_ingestion"])
    await db.exec(readFileSync(new URL("supabase/migrations/"+file+".sql",root),"utf8"))
  for(const [i,role] of accounts.entries())
    await db.exec(`insert into auth.users values ('${uid(i)}');update profiles set role='${role}' where id='${uid(i)}'`)
  const json=parse("historical_tickets.json"),csv=parse("historical_tickets.csv")
  assert.deepEqual(json,csv)
  await db.exec("set role anon")
  await assert.rejects(summary(),{code:"42501"})
  for(const i of [0,1]){
    await act(i)
    await assert.rejects(load("json",json),{code:"42501"})
    await assert.rejects(summary(),{code:"42501"})
  }
  await act(2)
  assert.equal((await load("json",json)).inserted,200)
  assert.equal((await load("csv",csv)).skipped,200)
  assert.equal((await load("json",json)).skipped,200)
  assert.deepEqual(await summary(),{runs:3,tickets:200,messages:1410,verified:160})
  assert.equal((await load("json",parse("invalid_tickets.json"))).rejected,3)
  assert.equal(await sql("select count(*)::int result from ingestion_errors"),3)
  await assert.rejects(db.query("select * from historical_ticket_messages"),{code:"42501"})
  await db.exec("reset role")
  assert.equal(await sql("select count(*)::int result from knowledge_records"),0)
  await db.exec("insert into knowledge_records(source_ticket_id,issue,resolution,verification,is_verified) select id,'sample','demo','demo',true from historical_tickets where source_id='HIST-0001'")
  await act(2)
  json[0][0].messages[0].body="Updated fictional complaint"
  assert.equal((await load("json",json)).updated,1)
  assert.equal((await summary()).messages,1410)
  const before=await summary()
  const copy=structuredClone(json[0][0])
  copy.source_ticket_id="ROLLBACK"
  await assert.rejects(load("json",[[copy,{}],[]]),{code:"22023"})
  assert.deepEqual(await summary(),before)
  await act(0)
  assert.equal(await sql("select count(*)::int result from ingestion_runs"),0)
  await db.exec("reset role")
  assert.equal(await sql("select is_verified result from knowledge_records"),false)
  await db.exec(readFileSync(new URL("supabase/migrations/20261229000100_privacy.sql",root),"utf8"))
  const worker = await sql("select credential result from solvanta_private.privacy_worker")
  const call=(action,id=null,scope=null,rows=null,version="test")=>sql(
    "select privacy_job($1,$2,$3,$4,$5) result",[action,version,id,scope,JSON.stringify(rows)])
  await act(2)
  await assert.rejects(call("summary"),{code:"42501"})
  await db.exec(`set request.headers='{"x-privacy-worker":"${worker}"}'`)
  for(const i of [0,1]){
    await act(i)
    await assert.rejects(call("summary"),{code:"42501"})
    await assert.rejects(db.query("select * from sanitized_records"),{code:"42501"})
  }
  await act(0)
  await db.query("select ticket_command('create',null,$1)",[JSON.stringify({subject:"Demo",description:"Fiction",product:"Sample"})])
  await act(2)
  assert.equal((await call("summary")).total,1612)
  const run=await call("start",null,"live")
  assert.equal(run.pending,2)
  const work=await call("next",run.id)
  const results=work.map(({kind,source_id})=>({kind,source_id,text:"[NAME]",status:"passed",counts:{NAME:1}}))
  assert.equal((await call("save",run.id,null,results)).passed,2)
  assert.equal((await call("start",null,"live")).skipped,2)
  assert.equal((await call("start",null,"live",null,"v2")).pending,2)
  assert.equal((await call("samples")).length,2)
  assert.equal((await call("summary")).counts.NAME,2)
  const history=await call("start",null,"historical")
  assert.equal(history.pending,1610)
  const part=await call("next",history.id)
  assert.equal(part.length,40)
  const blocked=part.map(({kind,source_id})=>({kind,source_id,text:null,status:"quarantined",counts:{},reason:"residual"}))
  assert.equal((await call("save",history.id,null,blocked)).quarantined,40)
  assert.equal((await call("quarantine")).length,20)
  await db.exec("reset role; update tickets set subject='Changed'")
  await act(2)
  assert.equal((await call("samples")).length,1)
  if(process.argv.includes("--triage")){
    const {testTriage}=await import("./triage.mjs")
    await testTriage({db,root,act,sql,worker})
    await act(2)
  }
  if(process.argv.includes("--knowledge")||process.argv.includes("--embeddings")){
    // Restore the original corpus after the changed-record regression test.
    await load("json",process.argv.includes("--benchmark")?csv:json)
    const {knowledgeTest}=await import("./knowledge.mjs")
    await knowledgeTest({db,root,act,sql,worker})
  }
  console.log("PASS privacy guards, live and historical scope, batching, reruns, quarantine, policy and source changes")
  console.log("PASS 200 inserted, CSV and JSON repeats skipped, 3 rejected, 1 update, role checks, rollback and stale knowledge invalidation")
} catch(error) {
  console.error(error.message,error.where,error.position)
  process.exitCode=1
} finally { await db.close() }
