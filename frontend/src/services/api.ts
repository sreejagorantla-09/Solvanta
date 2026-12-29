export const apiUrl = import.meta.env.VITE_API_URL || "http://localhost:8000"

export async function checkHealth(): Promise<string> {
  const response = await fetch(apiUrl + "/api/v1/health", {
    cache: "no-store",
    signal: AbortSignal.timeout(5000),
  })
  if (!response.ok) throw new Error("Health check failed")
  const data: unknown = await response.json()
  if (!data || typeof data !== "object" ||
      !("status" in data) || data.status !== "ok" ||
      !("message" in data) || typeof data.message !== "string" || !data.message.trim()) {
    throw new Error("Invalid health response")
  }
  return data.message
}
