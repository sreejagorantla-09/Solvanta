import {readFileSync} from "node:fs"
import assert from "node:assert/strict"

export async function embeddingTest({db,root,act,sql,worker,python}){
  await db.exec(readFileSync(new URL("supabase/migrations/20261231000100_embeddings.sql",root),"utf8"))
  const call=(action,batch=null,revision="r1",policy="test")=>sql(
    "select embedding_job($1,$2,'v1','MiniLM',$3,$4) result",[action,policy,revision,JSON.stringify(batch)])
  for(const i of [0,1]){
    await act(i)
    await assert.rejects(call("next"),{code:"42501"})
    await assert.rejects(db.query("select * from knowledge_embeddings"),{code:"42501"})
  }
  await act(2)
  await db.exec("set request.headers='{}'")
  await assert.rejects(call("summary"),{code:"42501"})
  await db.exec(`set request.headers='{"x-privacy-worker":"${worker}"}'`)
  assert.equal((await call("summary")).eligible,160)
  await db.exec("reset role")
  const rows=(await db.query("select * from solvanta_private.embedding_inputs('test','v1') order by knowledge_id")).rows
  const result=python(`from app.rag.embeddings.provider import embed,local,preview
from time import perf_counter as t
s=t()
local()
mid=t()
vectors=[v.tolist() for i in range(0,len(rows),16) for v in embed([r['input_text'] for r in rows[i:i+16]])]
print(json.dumps(dict(load=mid-s,encode=t()-mid,vectors=vectors,similarity=preview()['similarity'])))`,rows)
  console.log("Model load and encoding seconds",result.load,result.encode,"cosines",result.similarity)
  assert.ok(result.similarity[0]>result.similarity[1])
  await act(2)
  for(let i=0;i<160;i+=16){
    const next=await call("next")
    assert.deepEqual(next.map(r=>r.input_text),rows.slice(i,i+16).map(r=>r.input_text))
    const batch=next.map(({knowledge_id,source_revision,input_hash},j)=>({
      knowledge_id,source_revision,input_hash,embedding:JSON.stringify(result.vectors[i+j])}))
    if(i===0){
      await assert.rejects(call("save",[{...batch[0],embedding:"[1,2]"}]))
      assert.equal(await call("save",[{...batch[0],input_hash:"stale"}]),0)
    }
    assert.equal(await call("save",batch),16)
  }
  console.log("pgvector",await call("summary"))
  assert.equal((await call("summary")).embedded,160)
  assert.equal((await call("next")).length,0)
  assert.equal((await call("runs")).length,11)
  assert.equal((await call("summary",null,"new")).pending,160)
  assert.equal((await call("summary",null,"r1","changed")).embedded,0)
  await db.exec("reset role; begin")
  await db.query("update knowledge_records set is_verified=false where id=$1",[rows[0].knowledge_id])
  await act(2)
  assert.equal((await call("summary")).embedded,159)
  await db.exec("rollback; reset role")
  if(process.argv.includes("--benchmark")){
    const {benchmark}=await import("./benchmark.mjs")
    await benchmark({db,root,act,sql})
  }
  if(process.argv.includes("--retrieval")){
    const {retrievalTest}=await import("./retrieval.mjs")
    await retrievalTest({db,root,act,sql,worker,python})
  }
  if(process.argv.includes("--generation")){
    const {generationTest}=await import("./generation.mjs")
    await generationTest({db,root,act,sql,worker,python})
  }
  console.log("PASS pgvector permissions, dimensions, model change, stale inputs, verification and rerun")
}
