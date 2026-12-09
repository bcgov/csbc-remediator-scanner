import { Warnings } from "@/components/Warnings"
import { LiveCard } from "@/components/LiveCard"
import { TaskTable } from "@/components/TaskTable"
import { ACTIVE, useTasks } from "@/lib/tasks"
import { NewTask } from "@/components/NewTask"
import { RunHistory } from "@/components/RunHistory"
import { TaskDetail } from "@/components/TaskDetail"
import { useState } from "react"

export function Mission({}) {
  const snap = useTasks()
  const [open, setOpen] = useState<string>(), [dlg, setDlg] = useState(false)
  if (!snap) return <p className="text-sm text-muted-foreground">Loading live data...</p>
  const live = snap.tasks.filter((t) => ACTIVE.has(t.status))
  const counts: Record<string, number> = {}
  for (const p of snap.pending) counts[p.task_id] = (counts[p.task_id] || 0) + 1
  const own = new Set(live.map((t) => t.id))
  const rest = snap.pending.filter((p) => !own.has(p.task_id))
  return (
    <section className="space-y-5">
      <Warnings />
      <div>
        <h2 className="text-2xl font-bold">Mission Control</h2>
        <p className="text-sm text-muted-foreground">One row per run section in ops/run-log.md, in file order. Expand a run to see its recorded stage rows. "n/a" means not recorded.</p>
      </div>
      <div>
        <h3 className="text-lg font-bold">Live tasks</h3>
        <p className="text-sm text-muted-foreground">{snap.tasks.length ? "Select a row to see its exploration graph. A verdict of not_evaluated means no measured evaluation yet." : "The engine has no tasks yet."}</p>
      </div>
      <div className="space-y-4">
        {live.length ? live.map((t) => <LiveCard key={t.id} task={t} data={snap.details[t.id] || {}} pending={snap.pending.filter((p) => p.task_id === t.id)} />)
          : <LiveCard data={{}} pending={[]} />}
        {rest.length > 0 && <p className="text-sm text-muted-foreground">{rest.length} pending approval(s) for finished tasks.</p>}
      </div>
      <div className="glass rounded-lg border p-5"><TaskTable tasks={snap.tasks} counts={counts} open={open} onOpen={setOpen} onNew={() => setDlg(true)} /></div>
      {open && <TaskDetail key={open} id={open} onClose={() => setOpen(undefined)} />}
      <NewTask open={dlg} onClose={() => setDlg(false)} />
      <div className="glass rounded-lg border p-5"><RunHistory /></div>
      <footer className="text-xs text-muted-foreground">Not tracked yet (see ops/README.md): task completion rate, cost tracking, average execution time, readiness score, skill usage. This dashboard never estimates a missing value.</footer>
    </section>
  )
}
