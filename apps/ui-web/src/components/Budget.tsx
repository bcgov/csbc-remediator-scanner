import { motion } from "motion/react"
import { STATE, TERMINAL, type Task } from "@/lib/tasks"

type B = Task & { used_steps?: number; max_steps?: number; used_rounds?: number; max_rounds?: number }
const ratio = (u = 0, m = 0) => (m > 0 ? Math.min(1, Math.max(0, u / m)) : 0)
const cap = (u = 0, m = 0) => u + "/" + (m > 0 ? m : "\u221e")

export function Budget({ task, scope }: { task: Task; scope: string[] }) {
  const t = task as B
  const st = STATE[t.status] || [t.status, "var(--color-muted-foreground)", "\u2022"]
  const full = TERMINAL.has(t.status) || t.status === "awaiting_approval"
  const pct = full ? 1 : Math.max(ratio(t.used_steps, t.max_steps), ratio(t.used_rounds, t.max_rounds))
  return (
    <div className="space-y-2">
      <div className="flex justify-between gap-3 text-sm">
        <span className="text-muted-foreground">Budget used · Round {cap(t.used_rounds, t.max_rounds)} · Step {cap(t.used_steps, t.max_steps)}</span>
        <span className="font-bold" style={{ color: st[1] }}>{st[2]} {st[0]}</span>
      </div>
      <div role="progressbar" aria-label="Task progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(pct * 100)} className="h-2 overflow-hidden rounded-full bg-muted">
        <motion.div initial={{ width: 0 }} animate={{ width: pct * 100 + "%" }} transition={{ duration: 0.8 }} className="h-full rounded-full" style={{ background: st[1] }} />
      </div>
      {scope.map((s, i) => <p key={i} className={i ? "text-xs text-muted-foreground" : "text-sm text-muted-foreground"}>{s}</p>)}
    </div>
  )
}
