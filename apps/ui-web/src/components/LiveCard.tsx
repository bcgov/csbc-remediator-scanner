import { AnimatePresence, motion } from "motion/react"
import { useEffect, useRef } from "react"
import { ApprovalControls } from "@/components/ApprovalControls"
import { StepBar } from "@/components/StepBar"
import { DECISIONS, type Detail, type Pending, TERMINAL, type Task, json } from "@/lib/tasks"

const LOG_KIND: Record<string, string> = { approval_granted: "approval", planner_run: "planner" }
const BLANK: [string, string][] = [["Tool", "\u2014"], ["Target", "\u2014"], ["Mode", "\u2014"], ["Limits", "\u2014"]]

function limits(l: Record<string, any> = {}) {
  const r = l.max_requests ?? l.max_requests_total, parts: string[] = []
  if (r != null) parts.push("at most " + r + " requests")
  if (l.max_seconds != null) parts.push("in " + l.max_seconds + " seconds")
  return parts.length ? parts.join(" ") : "not recorded"
}

function scopeRows(s: Record<string, any>): [string, string][] {
  const t = s.target || {}
  return [["Tool", s.tool], ["Target", t.url || (t.host || "?") + ":" + (t.ports || []).join(",")], ["Mode", s.mode || s.tool], ["Limits", limits(s.limits)]]
}

const Row = ({ label, children }: { label: string; children: React.ReactNode }) => (
  <div className="grid grid-cols-[6rem_1fr] gap-3 border-t border-border py-2 text-sm"><span className="font-bold text-muted-foreground">{label}</span><div>{children}</div></div>
)
const Rows = ({ rows }: { rows: [string, string][] }) => (
  <table className="text-sm"><tbody>{rows.map(([k, v]) => <tr key={k}><th className="pr-4 text-left font-normal text-muted-foreground">{k}</th><td>{v}</td></tr>)}</tbody></table>
)

function Terminal({ events, active }: { events: Detail["stage_events"]; active: boolean }) {
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => { box.current?.scrollTo(0, box.current.scrollHeight) }, [events?.length])
  return (
    <div ref={box} className="max-h-48 overflow-auto rounded bg-background/60 p-2 font-mono text-xs">
      {events?.length ? events.map((e, i) => {
        const kind = LOG_KIND[e.kind] || e.kind, ok = e.kind === "hypothesis" && json(e.message).status === "confirmed"
        const text = json(e.message).sentence || String(e.kind).replace(/_/g, " ")
        return <motion.div key={i} initial={{ opacity: 0 }} animate={{ opacity: DECISIONS.test(e.kind) ? 1 : 0.5 }}
          className={ok ? "text-success" : ""}>{"[" + new Date(e.at * 1000).toLocaleTimeString("en-GB", { hour12: false }) + "]  " + kind.padEnd(9) + " " + text}</motion.div>
      }) : <div>No events yet</div>}
      {active && <span className="animate-pulse">{"\u258c"}</span>}
    </div>
  )
}

export function LiveCard({ task, data, pending }: { task?: Task; data: Detail; pending: Pending[] }) {
  const events = data.stage_events || [], decisions = events.filter((e) => DECISIONS.test(e.kind)).length
  const active = !!task && !TERMINAL.has(task.status), item = pending[0]
  const now = !task ? "Idle" : TERMINAL.has(task.status) ? "Finished: " + task.status : pending.length ? "Waiting for your approval" : task.status !== "running" ? "Idle" : "Running\u2026"
  const title = task ? "Live: " + task.app + " \u00b7 task " + String(task.id).slice(0, 8) + (task.model ? " \u00b7 model " + task.model : "") : "Ready to go \u00b7 no task running"
  return (
    <motion.div layout initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} data-needs-approval={pending.length ? "true" : undefined}
      className="glass glass-hover rounded-lg border p-5 shadow-sm">
      <h3 className="mb-2 flex items-center gap-3 font-bold">{title}
        <AnimatePresence>{pending.length > 0 && <motion.span initial={{ scale: 0 }} animate={{ scale: 1 }} exit={{ scale: 0 }} className="rounded-full bg-gold px-3 py-0.5 text-xs text-primary-foreground">Action needed: approve</motion.span>}</AnimatePresence>
      </h3>
      <Row label="Steps"><StepBar data={task ? data : {}} /></Row>
      <Row label="Now">{now}</Row>
      <Row label="Decisions"><strong>Decisions {task ? decisions : 0}</strong><Terminal events={task ? events : []} active={active || !task} /></Row>
      <Row label="Approval">
        <Rows rows={item ? scopeRows(item.scope || {}) : BLANK} />
        <p className="text-xs text-muted-foreground">{!task ? "Nothing to approve now" : item ? pending.length + " pending" : "No approval pending \u00b7 0 pending"}</p>
        {item && <ApprovalControls id={item.id} />}
      </Row>
      <Row label="Result"><span className="text-xs text-muted-foreground">{task ? "In progress" : "\u2014"}</span></Row>
    </motion.div>
  )
}
