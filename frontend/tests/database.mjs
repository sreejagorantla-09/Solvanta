import { PGlite } from '@electric-sql/pglite'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
const db = new PGlite()
const ids = [1,2,3,4].map(i=>'00000000-0000-4000-8000-00000000000'+i)
const [a,b,agent,admin] = ids
await db.exec(`create role anon; create role authenticated;
create schema auth;
create table auth.users(id uuid primary key);
create function auth.uid() returns uuid language sql as $$
 select current_setting('test.uid')::uuid $$;
grant usage on schema auth to authenticated;
insert into auth.users values ('${a}');`)
await db.exec(readFileSync(new URL('../../supabase/migrations/20261225000100_foundation.sql',import.meta.url),'utf8'))
await db.exec(`insert into auth.users values ('${b}'),('${agent}'),('${admin}');
update profiles set role='agent' where id='${agent}';
update profiles set role='admin' where id='${admin}';
insert into tickets(customer_id,assigned_agent_id,subject,description,product)
values ('${a}','${agent}','A','demo','app'),('${b}',null,'B','demo','app');
insert into ticket_messages(ticket_id,author_id,body) select id,customer_id,subject from tickets;
set role anon;`)
const denied = sql=>assert.rejects(db.query(sql),{code:'42501'})
await denied('select * from profiles')
await db.exec('reset role; set role authenticated')
for(const id of ids){
 await db.exec(`set test.uid='${id}'`)
 const profiles = (await db.query('select * from profiles')).rows
 assert.equal(profiles.length,id===admin?4:1)
 if(id===a || id===b) assert.equal(profiles[0].role,'customer')
 const expected = id===admin?[]:[id===b?'B':'A']
 for(const sql of ['select subject as item from tickets','select body as item from ticket_messages'])
   assert.deepEqual((await db.query(sql)).rows.map(r=>r.item),expected)
 await denied("update profiles set role='admin'")
 await denied('select * from historical_ticket_messages')
 await denied('insert into tickets default values')
}
await db.exec('reset role')
await db.exec(readFileSync(new URL('../../supabase/migrations/20261227000100_ticket_management.sql',import.meta.url),'utf8'))
await db.exec('set role anon')
await denied('select ticket_summary()')
await db.exec('reset role; set role authenticated')
const as = id => db.exec(`set test.uid='${id}'`)
let target = null
const act = async (op,data={}) => (await db.query(
  'select ticket_command($1,$2,$3) as id',[op,target,JSON.stringify(data)])).rows[0].id
await as(a)
target = await act('create',{subject:'Test', description:'Initial',product:'Demo',customer_id:b})
assert.equal((await db.query('select ticket_summary() s')).rows[0].s.total,2)
await assert.rejects(act('claim'),{code:'PT409'})
await as(b)
await assert.rejects(act('reply',{body:'Forbidden'}),{code:'P0002'})
await as(agent)
assert.equal((await db.query('select id from ticket_queue() where id=$1',[target])).rows.length,1)
await act('claim')
await db.exec(`reset role; update profiles set role='agent' where id='${admin}'; set role authenticated`)
await as(admin)
assert.equal((await db.query('select * from ticket_messages where ticket_id=$1',[target])).rows.length,0)
await assert.rejects(act('claim'),{code:'P0002'})
await assert.rejects(act('reply',{body:'Forbidden'}),{code:'P0002'})
await as(agent)
await assert.rejects(act('status',{status:'closed'}),{code:'PT409'})
await act('edit',{priority:'high',category:'Network'})
await act('reply',{body:'Please verify'})
await act('status',{status:'awaiting_customer'})
await as(a)
await act('feedback',{resolved:true})
await as(agent)
await act('status',{status:'closed'})
await as(a)
await act('archive')
await act('reopen')
const row=(await db.query('select * from tickets where id=$1',[target])).rows[0]
assert.equal(row.status,'in_progress')
assert.equal(row.archived_at,null)
assert.equal(row.customer_id,a)
assert.equal(row.assigned_agent_id,agent)
assert.equal(row.priority,'high')
assert.equal((await db.query('select * from ticket_messages where ticket_id=$1',[target])).rows.length,2)
await db.exec('reset role')
assert.equal((await db.query('select * from audit_events where resource_id=$1',[target])).rows.length,9)
// Force a late failure to prove the opening message and ticket roll back together.
await db.exec("alter table audit_events add constraint test_failure check(action <> 'ticket.create') not valid; set role authenticated")
await as(a)
await assert.rejects(act('create',{subject:'Rollback',description:'Should disappear',product:'Demo'}),{code:'23514'})
assert.equal((await db.query("select * from tickets where subject='Rollback'")).rows.length,0)
assert.equal((await db.query("select * from ticket_messages where body='Should disappear'")).rows.length,0)
console.log('PASS ticket lifecycle and access')
await db.close()
console.log('PASS migration, signup, anonymous denial, four identities, ticket and message isolation, write restrictions')
