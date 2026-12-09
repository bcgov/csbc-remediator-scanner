// The token comes from the URL fragment, is kept in sessionStorage for refreshes and then removed from the address bar.
const match = /(?:^|[#&])token=([0-9a-f]+)/.exec(location.hash)
let token: string | null = match ? match[1] : null
try {
  if (token) sessionStorage.setItem("csbc-token", token)
  else token = sessionStorage.getItem("csbc-token")
} catch {
  /* private window: the token stays in memory */
}
const view = /^#([a-z]+)&/.exec(location.hash)
if (match) history.replaceState(null, "", location.pathname + location.search + (view ? "#" + view[1] : ""))

export const hasToken = () => !!token

export async function api<T>(path: string): Promise<T> {
  const r = await fetch(path, { headers: { Authorization: "Bearer " + token } })
  if (!r.ok) throw new Error(path + " " + r.status)
  return r.json()
}

export async function post<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(path, { method: "POST", headers: { Authorization: "Bearer " + token, "Content-Type": "application/json" }, body: JSON.stringify(body) })
  const data: any = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(data.error || path + " returned " + r.status)
  return data
}

// Knowledge Health is build-time data embedded in the served dashboard page ("/"); there is no API for it.
export async function staticPage(): Promise<Document> {
  const r = await fetch("/", { cache: "no-store" })
  if (!r.ok) throw new Error("/ " + r.status)
  return new DOMParser().parseFromString(await r.text(), "text/html")
}

// Same contract as the old DEV tab call(): any method, JSON body only when given.
export async function call<T = any>(method: string, path: string, body?: unknown): Promise<T> {
  const r = await fetch(path, { method, headers: { Authorization: "Bearer " + token, ...(body === undefined ? {} : { "Content-Type": "application/json" }) }, body: body === undefined ? undefined : JSON.stringify(body) })
  const data: any = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(data.error || path + " returned " + r.status)
  return data
}
