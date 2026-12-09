import { useEffect, useState } from "react"
import { api } from "@/lib/api"

export type Run = { id: string; app: string; title: string; result: string; tone: string }
export type Detail = { stages: string; count: number; summary: string; rows: { head: string; span: string }[] }

const NONE = "not recorded"
const val = (v: unknown) => (v === undefined || v === null || v === "" ? NONE : String(v))

// Same source as the old page: GET /api/tasks (list) and GET /api/tasks/{id} (stage rows on open).
export function useRuns(): Run[] | null {
  const [runs, setRuns] = useState<Run[] | null>(null)
  useEffect(() => {
    api<any[]>("/api/tasks").then((tasks) => setRuns(tasks.map((t) => {
      const v = t.verification
      return {
        id: String(t.id), app: t.app || "", tone: t.status === "completed" ? "ok" : t.status === "failed" ? "bad" : "neutral",
        title: "Run " + (t.created_at ? new Date(t.created_at * 1000).toISOString().slice(0, 10) : NONE) + " " + val(t.id).slice(0, 8) + " " + val(t.goal),
        result: val(t.status) + " " + (v ? "confirmed " + (v.confirmed || 0) + " / not reproduced " + (v.not_reproduced || 0) : "confirmed " + NONE),
      }
    }))).catch(() => setRuns([]))
  }, [])
  return runs
}

export async function loadDetail(id: string): Promise<Detail> {
  const d: any = await api("/api/tasks/" + id)
  const ev: any[] = d.stage_events || [], seen = new Set<string>(), vulns: string[] = []
  for (const e of ev) {
    let h: any = {}
    if (e.kind !== "hypothesis") continue
    try { h = JSON.parse(e.message) } catch { continue }
    const key = h.subject + "|" + h.claim
    if (h.status !== "confirmed" || seen.has(key)) continue
    seen.add(key)
    vulns.push(val(h.subject) + " · " + (h.cvss_scored ? "CVSS " + val(h.cvss_scored.score) + " " + val(h.cvss_scored.rating) : "CVSS n/a"))
  }
  const found = (d.findings || []).map((f: any) => [val(f.id || f.label), f.severity, f.cvss && "CVSS " + f.cvss].filter(Boolean).join(" · "))
  const t = d.task || {}, c = d.coverage || {}
  const cov = c.in_scope == null ? NONE : "checked " + (c.in_scope_covered || 0) + " of " + (c.in_scope || 0) + " parts"
  return {
    count: ev.length, stages: vulns.length ? vulns.join("; ") : found.length ? found.join("; ") : "none",
    summary: "Planner: " + val(t.planner) + " · Rounds: " + val(t.used_rounds) + " · Steps: " + val(t.used_steps) + " · Coverage: " + cov,
    rows: ev.map((e) => ({ head: val(e.kind), span: val(e.message) + " · " + (e.at ? new Date(e.at * 1000).toLocaleString() : NONE) })),
  }
}
