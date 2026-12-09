import { motion } from "motion/react"
import { type Detail, TERMINAL, json } from "@/lib/tasks"

const GROUPS: [string, string[]][] = [["FIND", ["Approval", "Discover", "Triage"]], ["PROVE", ["Hypothesis", "Test FAILS = confirmed"]], ["FIX", ["Patch", "Recheck PASSES", "Report", "Accept"]]]
const ids = (t?: string) => (t ? t.split(",").filter((i) => i.trim()).length : 0)
const real = (n: string[]) => n.filter((x) => x !== "Accept")

export function retest(r?: string) {
  const f = /^fixed:\s*([^;]*)/i.exec(r || ""), o = /still open:\s*(.*)$/i.exec(r || "")
  return { fixed: ids(f?.[1]), open: ids(o?.[1]) }
}

function flags(d: Detail) {
  const ev = (k: string) => (d.stage_events || []).filter((e) => e.kind === k).map((e) => e.message)
  const hyp = ev("hypothesis").map(json)
  let scanned = false, triaged = false
  for (const e of d.stage_events || []) {
    if (e.kind === "toolrun" && /nmap|zap/.test(json(e.message).tool || "")) scanned = true
    else if (e.kind === "agent_why" && scanned) triaged = true
  }
  return {
    Approval: ev("approval_granted").length + ev("approval_preapproved").length > 0,
    Discover: scanned, Triage: triaged, Hypothesis: hyp.length > 0,
    "Test FAILS = confirmed": hyp.some((h) => h.status === "confirmed"),
    Patch: Boolean(d.remediation?.pr_url), "Recheck PASSES": retest(d.remediation?.retest).fixed > 0,
    Report: Boolean(d.report_sha), Accept: d.task?.owner_acceptance === "accepted",
  } as Record<string, boolean>
}

export function StepBar({ data }: { data: Detail }) {
  const f = flags(data), fix = data.remediation || {}
  const active = !!data.task && !TERMINAL.has(data.task.status)
  const all = GROUPS.flatMap(([, n]) => real(n))
  const complete = GROUPS.map(([, n], gi) => {
    const next = GROUPS[gi + 1]
    const own = real(n).every((x) => f[x])
    return !active || !next ? own : own && next[1].some((x) => f[x])
  })
  const ai = active ? complete.indexOf(false) : -1
  const names = ai < 0 ? [] : real(GROUPS[ai][1])
  const current = names.find((x) => !f[x]) || names[names.length - 1]
  const doneCount = all.filter((x) => f[x] && x !== current).length
  const rc = retest(fix.retest)
  return (
    <div aria-label="Task steps" className="space-y-2">
      <div className="grid grid-cols-3 gap-3">
        {GROUPS.map(([g, n], gi) => (
          <section key={g} data-done={complete[gi]}>
            <header className="mb-1 text-xs font-bold tracking-wide text-muted-foreground">{g}</header>
            <div className="grid gap-1" style={{ gridTemplateColumns: `repeat(${n.length}, 1fr)` }}>
              {n.map((x) => {
                const human = x === "Accept", cur = !human && active && x === current, done = Boolean(f[x]) && !cur
                const label = x === "Patch" && fix.pr_url ? "Patch: PR #" + fix.pr_number
                  : x === "Recheck PASSES" && f[x] && rc.open ? "Recheck: " + rc.fixed + "/" + (rc.fixed + rc.open) + " fixed"
                  : human && !f[x] ? "Accept: pending owner" : x
                return (
                  <div key={x} aria-current={cur ? "step" : undefined} className="relative overflow-hidden rounded border border-border px-2 py-1 text-xs">
                    <motion.span className={"absolute inset-0 origin-left " + (done ? "bg-success/40" : "bg-gold/30")} initial={false}
                      animate={{ scaleX: done ? 1 : cur ? 0.5 : 0 }} transition={{ duration: 0.6 }} />
                    <span className={"relative " + (cur ? "font-bold" : done ? "" : "text-muted-foreground")}>{(done ? "\u2713 " : cur ? "\u25b6 " : "") + label}</span>
                  </div>
                )
              })}
            </div>
          </section>
        ))}
      </div>
      <p className="text-xs text-muted-foreground">{doneCount + "/" + all.length + " steps"}</p>
      {fix.pr_url && <span className="text-xs text-muted-foreground">waiting for merge: PR #{fix.pr_number}</span>}
    </div>
  )
}
