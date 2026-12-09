import { useEffect, useState } from "react"
import { api, hasToken } from "@/lib/api"
import { ACTIVE } from "@/lib/tasks"

type Ev = { kind: string; message: string; at: number }
type Task = { id: string; status: string; app?: string; created_at?: number; verification?: { confirmed?: number } }
export type Live = { active: number; confirmed: number; pending: number; events: Ev[]; at: string } | null

const DECISIONS = /^(agent_why|hypothesis|telemetry|toolrun|pygate|planner_run|remediation|approval_granted)$/
const detail = (id: string) => api<{ stage_events?: Ev[] }>("/api/tasks/" + encodeURIComponent(id)).catch(() => null)

async function load(): Promise<NonNullable<Live>> {
  const tasks = await api<Task[]>("/api/tasks")
  const pending = await api<unknown[]>("/api/approvals?status=pending")
  const seen = new Set<string>()
  const withConfirmed = tasks.filter((t) => (t.verification?.confirmed || 0) > 0)
  for (const [t, d] of await Promise.all(withConfirmed.map(async (t) => [t, await detail(t.id)] as const)))
    for (const e of d?.stage_events || []) {
      if (e.kind !== "hypothesis") continue
      try {
        const m = JSON.parse(e.message)
        if (m.status === "confirmed") seen.add((t.app || "") + "|" + (m.subject || m.claim || ""))
      } catch { /* not JSON */ }
    }
  const newest = tasks.slice().sort((a, b) => (b.created_at || 0) - (a.created_at || 0)).slice(0, 3)
  const events = (await Promise.all(newest.map((t) => detail(t.id))))
    .flatMap((d) => d?.stage_events || []).filter((e) => DECISIONS.test(e.kind)).sort((a, b) => b.at - a.at).slice(0, 8)
  return { active: tasks.filter((t) => ACTIVE.has(t.status)).length, confirmed: seen.size, pending: pending.length, events, at: new Date().toLocaleTimeString() }
}

export function useOverview(): Live {
  const [live, setLive] = useState<Live>(null)
  useEffect(() => {
    if (!hasToken()) return
    let stop = false, timer: number
    const tick = () => load().then((l) => !stop && setLive(l)).catch(() => {}).finally(() => { if (!stop) timer = window.setTimeout(tick, 5000) })
    tick()
    return () => { stop = true; clearTimeout(timer) }
  }, [])
  return live
}
