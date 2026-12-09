import { AnimatePresence, motion } from "motion/react"
import { useEffect, useState } from "react"
import { api } from "@/lib/api"
import { Button } from "@/components/ui/button"
import type { Task } from "@/lib/tasks"

const sel = "h-9 rounded-md border border-border bg-field px-3 text-sm text-field-foreground"

function One({ t, first }: { t: Task; first: boolean }) {
  const [open, setOpen] = useState(first)
  const [url, setUrl] = useState("")
  const [msg, setMsg] = useState("")
  const [shown, setShown] = useState(false)
  useEffect(() => {
    if (!open || url) return
    api<{ diagram_url?: string }>("/api/tasks/" + encodeURIComponent(t.id))
      .then((d) => d.diagram_url ? setUrl(d.diagram_url) : setMsg("Diagram not built yet."))
      .catch((e) => setMsg("Diagram unavailable: " + e.message))
  }, [open, url, t.id])
  return (
    <details open={open} onToggle={(e) => setOpen(e.currentTarget.open)} className="glass rounded-lg border p-3">
      <summary className="cursor-pointer font-bold">Task diagram by layers · task {t.id.slice(0, 8)}</summary>
      <AnimatePresence>{open && (
        <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }} exit={{ opacity: 0, height: 0 }} className="overflow-hidden">
          {url && <iframe sandbox="allow-scripts" title={"Task diagram " + t.id} src={url} width="100%" height="720" onLoad={() => setShown(true)}
            className="mt-3 w-full rounded-md border border-border transition-opacity duration-500" style={{ opacity: shown ? 1 : 0 }} />}
          {msg && <p className="mt-2 text-sm text-muted-foreground">{msg}</p>}
          <p className="mt-2 text-sm">{url && <a className="underline" href={url} target="_blank" rel="noreferrer">Open full task diagram</a>}</p>
        </motion.div>
      )}</AnimatePresence>
    </details>
  )
}

export function TaskDiagrams({ tasks }: { tasks: Task[] }) {
  const [q, setQ] = useState("")
  const [app, setApp] = useState("")
  const apps = [...new Set(tasks.map((t) => t.app).filter(Boolean) as string[])].sort()
  const rows = tasks.filter((t) => (!app || t.app === app) && (!q || [t.id, t.app, t.goal, t.status].join(" ").toLowerCase().includes(q.toLowerCase())))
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
        <Button variant="outline" size="sm" onClick={() => { setQ(""); setApp("") }}>Clear filters</Button>
        <span className="text-sm text-muted-foreground" aria-live="polite">{rows.length} of {tasks.length} records shown</span>
      </div>
      {!tasks.length && <p className="text-sm text-muted-foreground">No saved task diagrams yet: one is written next to each report when a task ends.</p>}
      {rows.map((t) => <One key={t.id} t={t} first={t.id === tasks[0].id} />)}
    </div>
  )
}
