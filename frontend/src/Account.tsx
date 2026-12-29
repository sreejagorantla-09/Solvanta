import {Eye,EyeOff} from "lucide-react"
import { useEffect, useState, type FormEvent } from "react"
import { supabase } from "./services/supabase"
import { apiUrl } from "./services/api"

const register = location.pathname === "/register"
const action = register ? "Create account" : "Sign in"
const button = "w-full rounded-xl bg-indigo-700 p-3 font-semibold text-white disabled:opacity-50"

export default function Account() {
  const [token, setToken] = useState("")
  const [visible,showPassword]=useState(false)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState("")
  const [role, setRole] = useState("")

  useEffect(() => {
    const listener = supabase?.auth.onAuthStateChange((_, session) => {
      setToken(session?.access_token ?? "")
      if (!session) setRole("")
    })
    return () => listener?.data.subscription.unsubscribe()
  }, [])

  useEffect(() => {
    if (!token) return
    setRole("")
    const controller = new AbortController()
    setMessage("Checking your profile…")
    fetch(apiUrl + "/api/v1/auth/me", {
      headers: { Authorization: "Bearer " + token },
      signal: controller.signal,
    }).then(async response => {
      if (!response.ok) throw Error()
      const profile = await response.json()
      if (!controller.signal.aborted) {
        setRole(profile.role)
        if (location.pathname !== "/account") {
          const view = new URLSearchParams(location.search).get("view")
          const desk = view === "list" || (view === "new" && profile.role === "customer")
            ? "/desk?view=" + view : "/desk"
          location.replace(profile.role === "admin" ? "/admin" : desk)
        }
        setMessage("")
      }
    }).catch(() => {
      if (!controller.signal.aborted) setMessage("Could not verify your profile. Check the API and reload.")
    })
    return () => controller.abort()
  }, [token])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!supabase || busy) return
    const data = new FormData(event.currentTarget)
    setBusy(true)
    setMessage("")
    try {
      if (token) {
        const { error } = await supabase.auth.signOut({ scope: "local" })
        if (error) throw error
        location.replace("/login")
      } else {
        const credentials = { email: String(data.get("email")).trim(), password: String(data.get("password")) }
        const result = register
          ? await supabase.auth.signUp({ ...credentials, options: { emailRedirectTo: location.origin + "/login" } })
          : await supabase.auth.signInWithPassword(credentials)
        if (result.error) {
          const { code, status } = result.error
          if (status === 429) setMessage("Too many attempts. Wait a few minutes before trying again.")
          else if (code === "email_not_confirmed") setMessage("Confirm your email before signing in. Check your inbox and spam folder.")
          else if (code === "invalid_credentials") setMessage("Email or password not recognized. Check both fields and any saved sign-in details.")
          else if (status === 0 || (status !== undefined && status >= 500)) setMessage("Authentication service unavailable. Check your connection and try again later.")
          else if (code === "weak_password") setMessage("Choose a stronger password with at least eight characters.")
          else setMessage("Request declined. Check your details or contact the project administrator.")
          return
        }
        if (!result.data.session) setMessage("Check your email for a confirmation link, then sign in.")
      }
    } catch {
      setMessage(token ? "Sign out failed. Try again." : "Could not complete the request. Check your connection and try again.")
    } finally {
      setBusy(false)
    }
  }

  return <main className="mx-auto my-12 max-w-md rounded-3xl border border-slate-200 bg-white p-8 shadow-lg">
    <a href="/" className="accountBrand"><img width="152" src="/solvanta.svg" alt="Solvanta home"/></a>
    <h1 className="mt-7 mb-5 text-3xl font-bold">{token ? "Your account" : action}</h1>
    {!supabase && <p className="mb-5 text-amber-900">Sign-in is unavailable until Supabase is configured.</p>}
    {role && role !== "admin" && <a className="mb-5 block rounded-xl bg-indigo-50 p-4 font-semibold text-indigo-700" href="/desk">Open ticket dashboard →</a>}
    {role === "admin" && <a className="mb-5 block rounded-xl bg-indigo-50 p-4 font-semibold text-indigo-700" href="/admin">Open administration →</a>}
    <form onSubmit={submit} className="space-y-5">
      {token ? role && <p>Verified role · <strong>{role}</strong></p> : <>
        <label className="block">Email<input className="mt-1 w-full rounded-lg border p-3" name="email" type="email" autoComplete="email" required /></label>
        <div><label htmlFor="password">Password</label><div className="passwordField"><input id="password" className="mt-1 w-full rounded-lg border p-3" name="password" type={visible?"text":"password"} minLength={register ? 8 : 1} autoComplete={register ? "new-password" : "current-password"} required /><button type="button" aria-label={visible?"Hide password":"Show password"} onClick={()=>showPassword(!visible)}>{visible?<EyeOff size={18}/>:<Eye size={18}/>}</button></div></div>
        {register && <p>Use at least 8 characters.</p>}
      </>}
      <button className={button} disabled={busy || !supabase}>{busy ? "Please wait…" : token ? "Sign out" : action}</button>
      <p role="status">{message}</p>
    </form>
    {!token && <a className="text-indigo-700" href={register ? "/login" : "/register"}>{register ? "Sign in instead" : "Create account"}</a>}
  </main>
}
