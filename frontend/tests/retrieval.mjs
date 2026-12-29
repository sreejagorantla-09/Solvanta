import {readFileSync} from "node:fs"
import assert from "node:assert/strict"

export async function retrievalTest({db,root,act,sql,worker,python}){
  await db.exec(readFileSync(new URL("supabase/migrations/20270101000100_retrieval.sql",root),"utf8"))
  const queries=JSON.parse(readFileSync(new URL("data/evaluation/retrieval/cases.json",root),"utf8"))
  const truth=(await db.query("select id,issue,hypothesis,product,operating_system,error_codes from knowledge_records where is_verified")).rows
  const labels=queries.map(q=>truth.filter(r=>!q.none&&(!q.issue||r.issue===q.issue)&&
    (!q.product||r.product===q.product)&&(!q.os||r.operating_system===q.os)&&
    (!q.cause||r.hypothesis?.includes(q.cause))&&(!q.code||r.error_codes.includes(q.code))).map(r=>r.id))
  queries.forEach((q,i)=>assert.ok(q.none||labels[i].length,q.text))
  const call=(a={},action="search",ticket=null,policy="test")=>sql(
    "select retrieval_job($1,$2,'v1','MiniLM','r1',$3,$4,$5,$6,$7) result",
    [action,policy,a.query_text||"",a.query_vector||null,a.codes||[],JSON.stringify(a.filters||{}),ticket])
  await act(0)
  await assert.rejects(call(),{code:"42501"})
  await act(1)
  await db.exec("set request.headers='{}'")
  await assert.rejects(call(),{code:"42501"})
  await db.exec(`set request.headers='{"x-privacy-worker":"${worker}"}'`)
  const exact=await call({codes:["ERR_504"]})
  assert.ok(exact.rows.length>1&&exact.rows.every(r=>r.error_codes.includes("ERR_504")&&r.is_verified))
  const ticket=exact.rows[0].ticket
  assert.ok((await call({},"evidence",ticket)).length>=6)
  assert.equal(await call({},"evidence",ticket,"changed"),null)
  assert.equal((await call({codes:["ERR_50"]})).rows.length,0)
  assert.equal((await call({filters:{product_version:"99"}})).eligible,0)
  assert.equal((await call({filters:{product:"TaskFlow",error_code:"ERR_504"},codes:["ERR_504"]})).rows.every(r=>r.product==="TaskFlow"),true)
  await act(2)
  const prepared=python(`from app.rag.retrieval.pipeline import Search,prepare
print(json.dumps([prepare(Search(text=q["text"],mode=m)) for q in rows for m in ["keyword","semantic","hybrid"]]))`,queries)
  assert.ok(!JSON.stringify(prepared).includes("demo@example.com"))
  const sets=[], times=[]
  for(const [i,[params,hints]] of prepared.entries()){
    const start=performance.now()
    const result=await call(params)
    times.push(performance.now()-start)
    assert.equal(result.eligible,160)
    sets.push({rows:result.rows,hints})
  }
  const ranked=python(`from app.rag.retrieval.pipeline import rank
print(json.dumps([[[r["id"] for r in rank(s["rows"],h,5)] for h in [{},s["hints"]]] for s in rows]))`,sets)
  for(const [m,name] of ["keyword","semantic","hybrid","metadata"].entries()){
    let hits=0,recall=0,rr=0,n=0,empty=0
    labels.forEach((ids,i)=>{
      const top=ranked[i*3+Math.min(m,2)][m===3?1:0]
      if(!ids.length){if(!top.length)empty++;return}
      n++
      const count=top.filter(id=>ids.includes(id)).length
      hits+=count
      recall+=count/ids.length
      if(count)rr+=1/(1+top.findIndex(id=>ids.includes(id)))
    })
    console.log(name,"P@5 R@5 MRR@5",...[hits/(5*n),recall/n,rr/n].map(v=>v.toFixed(3)),"empty",empty)
  }
  for(const i of [4,14,15,16])console.log("Reviewed",i,ranked[i*3+2][1].map(id=>truth.find(r=>r.id===id).issue))
  assert.ok(ranked[14][1].length&&ranked[14][1].every(id=>labels[4].includes(id)))
  assert.equal(ranked[44][1].length,0)
  assert.equal(ranked.at(-1)[1].length,0)
  console.log("Median local SQL ms",times.sort((a,b)=>a-b)[24].toFixed(1))
  await db.exec("reset role")
}
