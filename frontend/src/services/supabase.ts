import { createClient } from "@supabase/supabase-js"

const url = import.meta.env.VITE_SUPABASE_URL
const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY
export const supabase = /^https:\/\/[a-z0-9-]+\.supabase\.co\/?$/.test(url)
  && key?.startsWith("sb_publishable_") ? createClient(url, key) : null
