import { AnimatePresence, motion } from "motion/react"
import { useState } from "react"
import { openReport } from "@/components/TaskDetail"
import { post } from "@/lib/api"
import { ACTIVE, STATE, type Task, durationText, findingsText, when } from "@/lib/tasks"

const PER = 20, DAY = 86400
const COLS = ["ID", "App", "Goal", "Status", "Findings C/H/M/L", "Approvals", "Created at", "Duration", "Actions"]
const isCurrent = (t: Task) => ACTIVE.has(t.status) || Date.now() / 1000 - (t.updated_at || t.created_at || 0) < DAY
const btn = "rounded border border-border px-3 py-1 text-sm disabled:opacity-50"

export function TaskTable({ tasks, counts, open, onOpen, onNew }: { tasks: Task[]; counts: Record<string, number> | null; open?: string; onOpen: (id: string) => void; onNew: () => void }) {
  const [tab, setTab] = useState("current"), [q, setQ] = useState(""), [st, setSt] = useState(""), [page, setPage] = useState(0)
  const shown = tasks.filter((t) => (tab === "current") === isCurrent(t) && (!st || t.status === st)
    && (!q.trim() || [t.id, t.app, t.goal].some((v) => String(v || "").toLowerCase().includes(q.trim().toLowerCase()))))
  const pages = Math.max(1, Math.ceil(shown.length / PER)), p = Math.min(page, pages - 1), start = p * PER
  const set = <T,>(f: (v: T) => void) => (v: T) => { f(v); setPage(0) }
  return (
    <div className="space-y-3">
      <div role="tablist" className="flex gap-2">
        {[["current", "Current tasks"], ["archived", "Archived"]].map(([k, l]) => (
          <button key={k} role="tab" aria-selected={tab === k} onClick={() => set(setTab)(k)} className={btn + (tab === k ? " border-gold text-gold" : "")}>{l}</button>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <input type="search" aria-label="Search tasks" placeholder="Search id / app / goal" value={q} onChange={(e) => set(setQ)(e.target.value)} className="rounded border border-border bg-field px-2 py-1 text-sm" />
        <select aria-label="Filter by status" value={st} onChange={(e) => set(setSt)(e.target.value)} className="rounded border border-border bg-field px-2 py-1 text-sm">
          <option value="">All statuses</option>{Object.entries(STATE).map(([k, v]) => <option key={k} value={k}>{v[0]}</option>)}
        </select>
        <span className="text-xs text-muted-foreground">{shown.length}/{tasks.length} tasks</span>
        <button id="new-task-button" onClick={onNew} className={btn + " bg-primary text-primary-foreground"}>+ New task</button>
      </div>
      <div className="max-h-96 overflow-auto">
        <table className="w-full text-left text-sm">
          <thead><tr>{COLS.map((c) => <th key={c} scope="col" className="px-2 py-1 text-xs text-muted-foreground">{c}</th>)}</tr></thead>
          <tbody><AnimatePresence initial={false}>
            {shown.slice(start, start + PER).map((t, i) => {
              const s = STATE[t.status] || [t.status, "var(--color-muted-foreground)", "\u2022"]
              return (
                <motion.tr key={t.id} tabIndex={0} initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.03 }}
                  onClick={() => onOpen(t.id)} onKeyDown={(e) => e.key === "Enter" && onOpen(t.id)}
                  className={"cursor-pointer border-t border-border hover:bg-muted/40 " + (open === t.id ? "bg-muted/40" : "")}>
                  <td className="px-2 py-1">{String(t.id).slice(0, 8)}</td><td className="px-2 py-1">{t.app}</td>
                  <td title={t.goal || ""} className="max-w-xs truncate px-2 py-1">{t.goal}</td>
                  <td className="whitespace-nowrap px-2 py-1" style={{ color: s[1] }}>{s[2] + " " + s[0]}</td>
                  <td className={"px-2 py-1" + (t.findings ? "" : " text-muted-foreground")}>{findingsText(t)}</td>
                  <td className="px-2 py-1">{counts ? counts[t.id] || 0 : "\u2014"}</td>
                  <td className="px-2 py-1">{when(t.created_at)}</td><td className="px-2 py-1">{durationText(t)}</td>
                  <td className="flex gap-1 px-2 py-1" onClick={(e) => e.stopPropagation()}>
                    <button title="View task" aria-label="View task" className={btn} onClick={() => onOpen(t.id)}>{"\u25ce"}</button>
                    {t.status === "completed" && <button title="View report" aria-label="View report" className={btn} onClick={() => openReport(t.id)}>{"\u2630"}</button>}
                    {ACTIVE.has(t.status) && <button title="Cancel" aria-label="Cancel" className={btn} onClick={() => post("/api/tasks/" + encodeURIComponent(t.id) + "/control", { action: "cancel" }).catch((e) => window.alert("Cancel failed: " + e.message))}>{"\u2715"}</button>}
                  </td>
                </motion.tr>
              )
            })}
          </AnimatePresence></tbody>
        </table>
      </div>
      <div className="flex items-center gap-2 text-xs text-muted-foreground">
        <span>{PER} per page · {shown.length ? start + 1 : 0}-{Math.min(start + PER, shown.length)} / {shown.length} total</span>
        <button disabled={p === 0} onClick={() => setPage(p - 1)} className={btn}>Previous</button>
        <button disabled={p >= pages - 1} onClick={() => setPage(p + 1)} className={btn}>Next</button>
      </div>
    </div>
  )
}
