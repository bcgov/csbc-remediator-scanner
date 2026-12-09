import { motion } from "motion/react"
import { useEffect, useState } from "react"
import { StepBar } from "@/components/StepBar"
import { api, post } from "@/lib/api"
import { ACTIVE, type Detail, STATE, TERMINAL, type Task } from "@/lib/tasks"

type Full = Detail & { coverage?: { total?: number; in_scope?: number; in_scope_covered?: number; assets?: { label: string; kind: string; in_scope: boolean; status: string }[] }; diagram_url?: string }
type T = Task & { used_steps?: number; max_steps?: number; used_rounds?: number; max_rounds?: number; error?: string }
const cap = (u = 0, m = 0) => (m > 0 ? u + "/" + m : u + "/\u221e")
const ratio = (u = 0, m = 0) => (m > 0 ? Math.min(1, u / m) : 0)
const btn = "rounded border border-border px-3 py-1 text-sm transition-transform active:scale-95 disabled:opacity-50"

export async function openReport(id: string) {
  try {
    const d = await api<{ state: string; error?: string; html?: string; markdown?: string; report?: unknown }>("/api/reports/" + encodeURIComponent(id))
    if (d.state !== "ready") throw new Error("report is " + d.state + (d.error ? ": " + d.error : ""))
    const body = d.html || d.markdown || JSON.stringify(d.report || d, null, 2)
    window.open(URL.createObjectURL(new Blob([body], { type: d.html ? "text/html;charset=utf-8" : "text/plain;charset=utf-8" })), "_blank", "noopener")
  } catch (e) { window.alert("Could not open the report: " + (e as Error).message) }
}

export function TaskDetail({ id, onClose }: { id: string; onClose: () => void }) {
  const [d, setD] = useState<Full>(), [msg, setMsg] = useState("")
  useEffect(() => {
    let stop = false, timer: number
    const tick = () => api<Full>("/api/tasks/" + encodeURIComponent(id)).then((x) => { if (!stop) { setD(x); setMsg(""); timer = window.setTimeout(tick, 3000) } })
      .catch((e) => { if (!stop) setMsg("Diagram unavailable: " + e.message) })
    tick()
    return () => { stop = true; clearTimeout(timer) }
  }, [id])
  const t = d?.task as T | undefined
  if (!d || !t) return <p className="text-sm text-muted-foreground">{msg || "Loading task..."}</p>
  const s = STATE[t.status] || [t.status, "var(--color-muted-foreground)", "\u2022"], cov = d.coverage || {}
  const pct = Math.round(Math.max(ratio(t.used_steps, t.max_steps), ratio(t.used_rounds, t.max_rounds)) * 100)
  const fill = TERMINAL.has(t.status) || t.status === "awaiting_approval" ? 100 : pct
  const missed = (cov.assets || []).filter((a) => a.in_scope && a.status !== "covered")
  const cancel = async () => { try { await post("/api/tasks/" + encodeURIComponent(id) + "/control", { action: "cancel" }) } catch (e) { setMsg("Cancel failed: " + (e as Error).message) } }
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="glass space-y-3 rounded-lg border p-5">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="font-bold">Task {t.id.slice(0, 8)} · {t.app}</h3><span style={{ color: s[1] }}>{s[2] + " " + s[0]}</span>
        <span className="flex-1" />
        {t.status === "completed" && <button className={btn} onClick={() => openReport(t.id)}>View report</button>}
        {ACTIVE.has(t.status) && <button className={btn} onClick={cancel}>Cancel</button>}
        <button className={btn} onClick={onClose}>Close</button>
      </div>
      <StepBar data={d} />
      <p className="text-xs text-muted-foreground">Budget used · Round {cap(t.used_rounds, t.max_rounds)} · Step {cap(t.used_steps, t.max_steps)}</p>
      <div role="progressbar" aria-label="Task progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={fill} className="h-1 overflow-hidden rounded bg-border">
        <motion.div className="h-full" style={{ background: s[1] }} initial={false} animate={{ width: fill + "%" }} />
      </div>
      {TERMINAL.has(t.status) && t.status !== "completed" && t.error && <p className="text-xs text-muted-foreground">Why it stopped: {t.error}</p>}
      {t.status === "awaiting_approval" && <p className="text-xs text-muted-foreground">Nothing runs until a pre-approval made in Admin matches this scope. The time budget restarts when it does.</p>}
      {(cov.total || 0) > 0 && <div className="text-sm">
        <p>This scan checked {cov.in_scope_covered || 0} of {cov.in_scope || 0} parts in scope</p>
        <p className="text-xs text-muted-foreground">{cov.total} parts known for this app in total</p>
        {missed.length > 0 && <details><summary>Not checked in this scan ({missed.length})</summary>{missed.map((a, i) => <div key={i} className="text-xs text-muted-foreground">{a.label + " \u00b7 " + a.kind}</div>)}</details>}
      </div>}
      {d.diagram_url ? <iframe sandbox="allow-scripts" title="Task diagram by layers (Archify)" src={d.diagram_url} width="100%" height="720" className="w-full rounded-md border border-border" />
        : <p className="text-sm text-muted-foreground">{msg || "Diagram not built yet."}</p>}
      {msg && d.diagram_url && <p className="text-xs text-muted-foreground">{msg}</p>}
    </motion.div>
  )
}
