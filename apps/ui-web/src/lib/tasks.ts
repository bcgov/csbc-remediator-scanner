import { useEffect, useState } from "react"
import { api, hasToken } from "@/lib/api"

export type Ev = { kind: string; message: string; at: number }
export type Task = {
  id: string; status: string; app?: string; goal?: string; model?: string; created_at?: number; updated_at?: number
  findings?: { critical?: number; high?: number; medium?: number; low?: number; confirmed?: number }
  remediation?: { pr_url?: string; pr_number?: number; retest?: string }
  owner_acceptance?: string
}
export type Detail = { task?: Task; stage_events?: Ev[]; remediation?: Task["remediation"]; report_sha?: string; graph?: unknown }
export type Pending = { id: string; task_id: string; scope?: Record<string, unknown> }

export const STATE: Record<string, [string, string, string]> = {
  created: ["Created", "var(--color-muted-foreground)", "\u2022"], queued: ["Queued", "var(--color-muted-foreground)", "\u2022"],
  running: ["Running", "var(--color-gold)", "\u25b6"], pausing: ["Pausing", "var(--color-muted-foreground)", "\u2016"],
  paused: ["Paused", "var(--color-muted-foreground)", "\u2016"], awaiting_approval: ["Waiting for human approval", "var(--color-warning)", "!"],
  completed: ["Completed", "var(--color-success)", "\u2713"], blocked: ["Blocked", "var(--color-destructive)", "\u2715"],
  failed: ["Failed", "var(--color-destructive)", "\u2715"], cancelled: ["Cancelled", "var(--color-muted-foreground)", "\u2715"],
  interrupted: ["Interrupted", "var(--color-muted-foreground)", "\u2715"],
}
export const ACTIVE = new Set(["queued", "running", "paused", "pausing", "awaiting_approval"])
export const TERMINAL = new Set(["completed", "blocked", "failed", "cancelled", "interrupted"])
export const DECISIONS = /^(agent_why|hypothesis|telemetry|toolrun|pygate|planner_run|remediation|approval_granted)$/

export const json = (s?: string): Record<string, any> => { try { return JSON.parse(s || "") || {} } catch { return {} } }
export const when = (s?: number) => (typeof s === "number" ? new Date(s * 1000).toLocaleString() : "n/a")

export function durationText(t: Task) {
  const end = TERMINAL.has(t.status) ? t.updated_at : Date.now() / 1000
  if (typeof t.created_at !== "number" || typeof end !== "number") return "n/a"
  const s = Math.max(0, Math.round(end - t.created_at))
  return s >= 3600 ? Math.floor(s / 3600) + "h " + Math.floor((s % 3600) / 60) + "m" : Math.floor(s / 60) + "m " + (s % 60) + "s"
}

export function findingsText(t: Task) {
  const f = t.findings
  if (!f) return "Not available yet"
  const fix = t.remediation?.pr_url ? " \u00b7 fix: PR #" + t.remediation.pr_number : ""
  return [f.critical, f.high, f.medium, f.low].map((n) => n || 0).join("/") + " (" + (f.confirmed || 0) + " confirmed)" + fix
}

export type Snap = { tasks: Task[]; pending: Pending[]; details: Record<string, Detail> }

async function load(): Promise<Snap> {
  const tasks = await api<Task[]>("/api/tasks")
  const pending = await api<Pending[]>("/api/approvals?status=pending").catch(() => [] as Pending[])
  const details: Snap["details"] = {}
  await Promise.all(tasks.filter((t) => ACTIVE.has(t.status)).map(async (t) => {
    details[t.id] = await api<Detail>("/api/tasks/" + encodeURIComponent(t.id)).catch(() => ({}))
  }))
  return { tasks, pending, details }
}

// Same cadence as the old page: 2 s while a task is active, 5 s otherwise.
export function useTasks(): (Snap & { at: string }) | null {
  const [snap, setSnap] = useState<(Snap & { at: string }) | null>(null)
  useEffect(() => {
    if (!hasToken()) return
    let stop = false, timer: number
    const tick = () => load().then((s) => {
      if (stop) return
      setSnap({ ...s, at: new Date().toLocaleTimeString() })
      timer = window.setTimeout(tick, s.tasks.some((t) => ACTIVE.has(t.status)) ? 2000 : 5000)
    }).catch(() => { if (!stop) timer = window.setTimeout(tick, 5000) })
    tick()
    return () => { stop = true; clearTimeout(timer) }
  }, [])
  return snap
}
