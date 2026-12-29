import { useEffect, useState } from "react"
import { apiUrl, checkHealth } from "./services/api"



type State = "checking" | "online" | "offline"

export default function App() {
  const [state, setState] = useState<State>("checking")
  const [message, setMessage] = useState("")
  const [time, setTime] = useState("")

  async function refresh() {
    setState("checking")
    try {
      setMessage(await checkHealth())
      setState("online")
    } catch {
      setMessage("Check that FastAPI is running and the API address is correct, then try again.")
      setState("offline")
    }
    setTime(new Date().toLocaleTimeString())
  }

  useEffect(() => { void refresh() }, [])
  const busy = state === "checking"
  return <div className="px-5 sm:px-10" data-state={state}>
    <header className="mx-auto flex max-w-6xl items-center justify-end border-b border-slate-200 py-6">

      <nav className="flex gap-3 text-sm font-semibold text-indigo-700">

        <a href={apiUrl + "/docs"} target="_blank" rel="noreferrer">API docs ↗</a>
      </nav>
    </header>

    <main className="mx-auto max-w-xl py-12 text-center sm:py-20">
      <p className="text-xs font-bold tracking-[.16em] text-indigo-700 uppercase">Intelligent Ticket Resolution</p>
      <h1 className="mt-4 text-4xl font-bold tracking-tight sm:text-5xl">System status</h1>
      <p className="mt-3 text-slate-600">Retrieve smarter. Resolve faster.</p>
      <section className="mt-9 overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-xl shadow-indigo-950/5">
        <div className="diagram flex items-center justify-center px-6 py-9">
          <div><div className="node"><svg viewBox="0 0 32 32"><rect x="3" y="5" width="26" height="22" rx="4"/><path d="M3 12H29M8 8.5h1m3 0h1M11 18l-3 2 3 2m10-4 3 2-3 2"/></svg></div>React</div>
          <div className="mb-7 flex w-2/5 items-center text-[var(--tone)]" aria-hidden="true">
            <div className="grow border-t-2 border-dashed"/>
            <svg width="42" height="42" viewBox="0 0 42 42" fill="white" stroke="currentColor" strokeWidth="2">
              <circle cx="21" cy="21" r="19"/>
              <path d={state === "offline" ? "M15 15l12 12m0-12L15 27" : "M9 21h6l4-9 5 18 3-9h6"} fill="none" strokeLinejoin="round"/>
            </svg>
            <div className="grow border-t-2 border-dashed"/>
          </div>
          <div><div className="node"><svg viewBox="0 0 32 32">{[4,18].map(y=><g key={y}><rect x="3" y={y} width="26" height="10" rx="3"/><path d={`M8 ${y+5}h1m4 0h1`}/></g>)}</svg></div>FastAPI</div>
        </div>
        <div className="p-7">
          <div role="status">
            <h2 className="text-xl font-bold"><span className="mr-2 inline-block size-2.5 rounded-full bg-[var(--tone)]"/>
              {{checking:"Checking connection…", online:"Backend connected", offline:"Connection failed"}[state]}</h2>
            <p className="mt-2 text-sm text-slate-600">{busy ? "Waiting for FastAPI…" : message}</p>
          </div>
          <button disabled={busy} onClick={refresh} className="mt-6 w-full cursor-pointer rounded-xl bg-indigo-700 py-3 font-semibold text-white hover:bg-indigo-800 disabled:opacity-60">Check connection</button>
          <p className="mt-4 text-xs text-slate-500">Last checked {time || "—"}</p>
        </div>
      </section>
      <p className="mt-6 text-sm text-slate-600">Frontend running · Local development</p>
    </main>
  </div>
}
