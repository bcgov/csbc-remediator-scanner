import { AnimatePresence, motion } from "motion/react"
import { useState } from "react"
import { Button } from "@/components/ui/button"
import { type Detail, type Run, loadDetail, useRuns } from "@/lib/runs"

const sel = "h-9 rounded-md border border-border bg-field px-3 text-sm text-field-foreground"
const TONE: Record<string, string> = { ok: "text-success", bad: "text-destructive", warn: "text-warning" }

function Row({ r, i }: { r: Run; i: number }) {
  const [open, setOpen] = useState(false), [d, setD] = useState<Detail | null>(null), [err, setErr] = useState("")
  const toggle = (o: boolean) => { setOpen(o); if (o && !d) loadDetail(r.id).then(setD).catch((e) => setErr("Detail unavailable: " + e.message)) }
  return (
    <motion.tr initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: Math.min(i, 15) * 0.02 }} className="border-t border-border align-top">
      <td className="px-2 py-2">
        <details open={open} onToggle={(e) => toggle(e.currentTarget.open)}>
          <summary className="cursor-pointer">{r.title}</summary>
          <AnimatePresence>{open && (
            <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }} exit={{ opacity: 0, height: 0 }} className="overflow-hidden">
              <p className="mt-2 text-xs text-muted-foreground">{err || (d ? d.summary : "Open to load the stage rows.")}</p>
              <ol className="mt-1 space-y-1 text-sm">{d?.rows.map((x, k) => <li key={k}><strong>{x.head}</strong><br /><span className="text-xs text-muted-foreground">{x.span}</span></li>)}</ol>
            </motion.div>
          )}</AnimatePresence>
        </details>
      </td>
      <td className="px-2 py-2">{r.app}</td><td className="px-2 py-2">{d ? d.stages : "…"}</td>
      <td className={"px-2 py-2 " + (TONE[r.tone] || "text-muted-foreground")}>{r.result}</td><td className="px-2 py-2">{d ? d.count : "…"}</td>
    </motion.tr>
  )
}

export function RunHistory() {
  const runs = useRuns()
  const [q, setQ] = useState(""), [app, setApp] = useState("")
  if (!runs) return <p className="text-sm text-muted-foreground">Loading run history...</p>
  const apps = [...new Set(runs.map((r) => r.app))].sort()
  const rows = runs.filter((r) => (!app || r.app === app) && (!q || [r.title, r.app, r.result].join(" ").toLowerCase().includes(q.toLowerCase())))
  const clear = () => { setQ(""); setApp("") }
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1 text-sm font-bold">Search records
          <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search this view" autoComplete="off" className={sel + " w-64 font-normal"} />
        </label>
        <label className="flex flex-col gap-1 text-sm font-bold">Application
          <select value={app} onChange={(e) => setApp(e.target.value)} className={sel + " font-normal"}>
            <option value="">All applications</option>{apps.map((a) => <option key={a}>{a}</option>)}
          </select>
        </label>
        <Button variant="outline" size="sm" onClick={clear}>Clear filters</Button>
      </div>
      <p className="text-sm text-muted-foreground" role="status" aria-live="polite">{rows.length + " of " + runs.length + " records shown"}</p>
      <div className="max-h-[32rem] overflow-auto" role="region" aria-label="Run history and recorded stages" tabIndex={0}>
        <table className="w-full text-left text-sm">
          <caption className="mb-2 text-left font-bold">Run history and recorded stages</caption>
          <thead><tr>{["Run / recorded stages", "Application", "Finding / stage", "Recorded result", "Stage rows"].map((c) => <th key={c} scope="col" className="px-2 py-1 text-xs text-muted-foreground">{c}</th>)}</tr></thead>
          <tbody>{rows.map((r, i) => <Row key={r.title + i} r={r} i={i} />)}</tbody>
        </table>
      </div>
      {!rows.length && <p className="text-sm text-muted-foreground">{runs.length ? "No matching records. Clear the filters to see all records." : "No live runs recorded."}</p>}
    </div>
  )
}
