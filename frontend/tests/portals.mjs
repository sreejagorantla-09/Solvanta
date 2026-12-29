import { PGlite } from "@electric-sql/pglite"
import { vector } from "@electric-sql/pglite-pgvector"
import { readdirSync, readFileSync } from "node:fs"
import assert from "node:assert/strict"

const db = new PGlite({extensions:{vector}})
const dir = new URL("../../supabase/migrations/",import.meta.url)
const uid = i=>"00000000-0000-4000-8000-00000000000"+i
const act = i=>db.exec("set role authenticated; set test.uid='"+uid(i)+"'")
const call = async (op,term="",id=null,before=null,after=null,stamp=null)=>
 (await db.query("select portal_admin($1,$2,'',1,$3,$4,$5,$6) result",[op,term,id,before,after,stamp])).rows[0].result
try{
 await db.exec(`create role anon;create role authenticated;create schema auth;
 create table auth.users(id uuid primary key,email text);
 create function auth.uid() returns uuid language sql as $$ select current_setting('test.uid')::uuid $$;
 grant usage on schema auth to authenticated;`)
 for(const name of readdirSync(dir).filter(n=>n.endsWith(".sql")).sort())
   await db.exec(readFileSync(new URL(name,dir),"utf8"))
 const tables=(await db.query(`select relname, relrowsecurity,
     has_table_privilege('anon',oid,'SELECT,INSERT,UPDATE,DELETE') as anonymous_access
   from pg_class where relnamespace='public'::regnamespace and relkind in ('r','p')`)).rows
 assert.ok(tables.some(t=>t.relname==="tickets"))
 assert.deepEqual(tables.filter(t=>!t.relrowsecurity || t.anonymous_access),[])
 console.log("PASS row security and anonymous grants on",tables.length,"public tables")
 for(const [i,role] of ["customer","agent","admin","customer"].entries()){
   await db.query("insert into auth.users values($1,$2)",[uid(i),"user"+i+"@example.com"])
   await db.query("update profiles set role=$1 where id=$2",[role,uid(i)])
 }
 for(const i of [0,1]){
   await act(i)
   for(const op of ["users","history","change","overview"])await assert.rejects(call(op),{code:"42501"})
 }
 await act(0)
 const ticket=(await db.query("select ticket_command('create',null,$1) id",[JSON.stringify({product:"Example",subject:"Slow dashboard",description:"Example test ticket"})])).rows[0].id
 const command=(op,data={})=>db.query("select ticket_command($1,$2,$3)",[op,ticket,JSON.stringify(data)])
 const messages=async()=> (await db.query("select id,body from ticket_messages where ticket_id=$1 order by id",[ticket])).rows
 await act(3)
 assert.equal((await db.query("select * from tickets")).rows.length,0)
 assert.deepEqual(await messages(),[])
 await assert.rejects(command("reply",{body:"Wrong customer"}),{code:"P0002"})
 await act(2)
 const stats=await call("overview")
 const report=JSON.parse(readFileSync(new URL("../../data/evaluation/benchmark/report.json",import.meta.url),"utf8"))
 const metrics=async (op,body=null,id=null)=>(await db.query("select evaluation_admin($1,$2,$3) result",[op,body?JSON.stringify(body):null,id])).rows[0].result
 const totals=await metrics("analytics")
 assert.equal(totals.total,1)
 assert.equal(totals.open,1)
 assert.equal(totals.hours,null)
 assert.equal(totals.trend.length,30)
 assert.equal(totals.trend[29].tickets,1)
 assert.equal(totals.reviewed,0)
 await assert.rejects(metrics("save",{}),{code:"22023"})
 const saved=await metrics("save",report)
 await db.exec("reset role")
 await db.exec(readFileSync(new URL("20270106000100_evaluation.sql",dir),"utf8"))
 await act(2)
 assert.equal((await metrics("save",report)).id,saved.id)
 assert.equal((await metrics("history")).length,1)
 assert.deepEqual((await metrics("load",null,saved.id)).quality,report.quality)
 for(const i of [0,1]){
   await act(i)
   for(const op of ["analytics","history","save","load"])await assert.rejects(metrics(op),{code:"42501"})
 }
 await act(2)
 console.log("PASS analytics, admin guards, benchmark persistence, deduplication and readback")
 assert.equal(stats.users,4)
 assert.equal(stats.active,1)
 assert.equal(stats.runs,0)
 await act(1)
 await command("claim")
 await command("reply",{body:"Please verify the dashboard now."})
 await command("status",{status:"awaiting_customer"})
 await act(0)
 await command("feedback",{resolved:true})
 await act(1)
 await command("status",{status:"closed"})
 await act(0)
 const beforeArchive=await messages()
 assert.equal(beforeArchive.length,2)
 await command("archive")
 assert.ok((await db.query("select archived_at from tickets where id=$1",[ticket])).rows[0].archived_at)
 await command("reopen")
 assert.deepEqual(await messages(),beforeArchive)
 const reopened=(await db.query("select * from tickets where id=$1",[ticket])).rows[0]
 assert.equal(reopened.status,"in_progress")
 assert.equal(reopened.archived_at,null)
 assert.equal(reopened.assigned_agent_id,uid(1))
 await act(3)
 assert.deepEqual(await messages(),[])
 await act(2)
 const after=await metrics("analytics")
 assert.equal(after.reopened,1)
 assert.equal(after.resolved,0)
 assert.equal(after.ever_resolved,1)
 console.log("PASS full schema archive, reopen, ownership, retained thread and analytics")
 const [p]=await call("users","user3@")
 await assert.rejects(call("change","",p.id,"customer","admin",p.updated_at),{code:"42501"})
 await assert.rejects(call("change","",uid(2),"admin","agent",p.updated_at),{code:"42501"})
 const [owner]=await call("users","user0@")
 await assert.rejects(call("change","",owner.id,"customer","agent",owner.updated_at),{code:"PT409"})
 assert.equal((await call("change","",p.id,"customer","agent",p.updated_at)).role,"agent")
 await assert.rejects(call("change","",p.id,"customer","agent",p.updated_at),{code:"PT409"})
 assert.equal((await call("history"))[0].action,"role.customer.agent")
 console.log("PASS migrations, live totals, isolation, admin-only search, role restrictions, conflict and audit")
}catch(e){console.error(e.message,e.code,e.where);process.exitCode=1}finally{await db.close()}
