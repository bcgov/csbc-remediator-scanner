import { motion } from "motion/react"
import { useEffect, useState } from "react"
import { api } from "@/lib/api"
import { useTasks, type Task } from "@/lib/tasks"
import { Budget } from "@/components/Budget"
import { TaskDiagrams } from "@/components/TaskDiagrams"
import { Warnings } from "@/components/Warnings"

type Cov = { in_scope?: number; in_scope_covered?: number; total?: number }
type Det = { task?: Task; coverage?: Cov; diagram_url?: string }

async function openReport(id: string) {
  try {
    const d = await api<any>("/api/reports/" + encodeURIComponent(id))
    if (d.state !== "ready") throw new Error("report is " + d.state + (d.error ? ": " + d.error : ""))
    const body = d.html || d.markdown || JSON.stringify(d.report || d, null, 2)
    window.open(URL.createObjectURL(new Blob([body], { type: d.html ? "text/html;charset=utf-8" : "text/plain;charset=utf-8" })), "_blank", "noopener")
  } catch (e) { window.alert("Could not open the report: " + (e as Error).message) }
}

export function Evidence() {
  const snap = useTasks()
  const tasks = snap?.tasks ?? []
  const [pick, setPick] = useState("")
  const [det, setDet] = useState<Det | null>(null)
  const [err, setErr] = useState("")
  const [shown, setShown] = useState("")
  const id = tasks.some((t) => t.id === pick) ? pick : tasks[0]?.id ?? ""
  useEffect(() => {
    if (!id) return
    let stop = false
    api<Det>("/api/tasks/" + encodeURIComponent(id)).then((d) => { if (!stop) { setDet(d); setErr("") } }).catch((e) => !stop && setErr("Diagram unavailable: " + e.message))
    return () => { stop = true }
  }, [id, snap?.at])
  const cov = det?.coverage || {}
  const scope = err ? [err] : !tasks.length ? [snap ? "The engine has no tasks yet." : ""] : ["This scan checked " + (cov.in_scope_covered || 0) + " of " + (cov.in_scope || 0) + " parts in scope", (cov.total || 0) + " parts known for this app in total"]
  return (
    <section className="space-y-4">
      <Warnings />
      <h2 className="text-xl font-bold">Evidence & Tests</h2>
      <p className="text-muted-foreground">Inspect finding references and reported activity. These maps show explicit links, not a claim that a test passed, a finding is fixed or a human accepted it.</p>
      <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} whileHover={{ y: -2 }} className="glass glass-hover space-y-3 rounded-lg border p-5">
        <h3 className="font-bold">Task diagram by layers (Archify)</h3>
        {det?.task ? <Budget task={det.task} scope={scope} /> : <p className="text-sm text-muted-foreground">{scope[0]}</p>}
        <div className="flex flex-wrap items-center gap-3">
          <select aria-label="Task to show" value={id} onChange={(e) => setPick(e.target.value)} className="rounded-md border border-border bg-card px-2 py-1 text-sm">
            {tasks.map((t) => <option key={t.id} value={t.id}>{t.id.slice(0, 8)} · {t.goal} · {t.status}</option>)}
          </select>
          {id && <button className="text-sm underline" onClick={() => openReport(id)}>View report</button>}
        </div>
        {det?.diagram_url ? (
          <iframe sandbox="allow-scripts" key={det.diagram_url} title="Task diagram by layers (Archify)" src={det.diagram_url} width="100%" height="720"
            onLoad={() => setShown(det.diagram_url!)} className="w-full rounded-md border border-border transition-opacity duration-500" style={{ opacity: shown === det.diagram_url ? 1 : 0 }} />
        ) : id && det && !err ? <p className="text-sm text-muted-foreground">Diagram not built yet.</p> : null}
      </motion.div>
      <TaskDiagrams tasks={tasks} />
      <p className="text-xs text-muted-foreground">Launcher session IDs and assessment run IDs are distinct. A finding link requires the exact app plus a referenced finding record or canonical artifact path from the same assessment run. No relationship is guessed from a matching finding ID, timestamp or stage name.</p>
      <footer className="text-xs text-muted-foreground">Not tracked yet (see ops/README.md): task completion rate, cost tracking, average execution time, readiness score, skill usage. This dashboard never estimates a missing value.</footer>
    </section>
  )
}
