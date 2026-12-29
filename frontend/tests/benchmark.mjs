import {readFileSync,writeFileSync} from "node:fs"
import assert from "node:assert/strict"

export async function benchmark({db,root,act,sql}){
  const dir=new URL("data/evaluation/benchmark/",root)
  const inputs=JSON.parse(readFileSync(new URL("inputs.tmp.json",dir),"utf8"))
  await db.exec(readFileSync(new URL("supabase/migrations/20270101000100_retrieval.sql",root),"utf8"))
  const evidence=(await db.query(`select h.source_id,t.messages from solvanta_private.threads('test') t
    join historical_tickets h on t.id=h.id join knowledge_records k on k.source_ticket_id=t.id
    where k.is_verified and h.source_verified`)).rows
  assert.equal(evidence.length,160)
  assert.ok(evidence.every(r=>r.messages[0].text!=="Updated fictional complaint"))
  await act(2)
  const sets=[]
  for(const item of inputs.rows){
    const methods=[]
    for(const [a,hints,prep] of item.searches){
      const start=performance.now()
      const result=await sql("select retrieval_job('search','test','v1','MiniLM','r1',$1,$2,$3,$4) result",
        [a.query_text||"",a.query_vector||null,a.codes||[],JSON.stringify(a.filters||{})])
      methods.push({rows:result.rows,hints,ms:performance.now()-start+prep})
    }
    sets.push({id:item.id,methods})
    if(sets.length%20===0)console.log("Queries completed",sets.length)
  }
  writeFileSync(new URL("matches.tmp.json",dir),JSON.stringify({hash:inputs.hash,evidence,sets}))
  await db.exec("reset role")
}
