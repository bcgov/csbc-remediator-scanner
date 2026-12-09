import { motion } from "motion/react"
import { useCallback } from "react"
import { call } from "@/lib/api"
import { Btn, Card, Note, usePoll } from "./Kit"

type Check = { name: string; status: string; detail: string }
const COLOR: Record<string, string> = { healthy: "var(--success)", not_connected: "var(--muted)", degraded: "var(--warning)", unknown: "var(--muted)" }
const nice = (s: string) => s.replace("_", " ")
const overall = (items: Check[]) => items.some((i) => i.status === "degraded") ? "degraded" : items.every((i) => i.status === "healthy") ? "healthy" : "not_connected"

const HRow = ({ title, status, checks }: { title: string; status: string; checks: Check[] }) => (
  <div>
    <span title={nice(status)} className={"mr-2 inline-block size-3 rounded-full " + (status === "healthy" ? "animate-pulse" : "")} style={{ background: COLOR[status] }} />
    <strong>{title + ": " + nice(status)}</strong>
    <Note>{checks.map((i) => i.name + " (" + nice(i.status) + "): " + i.detail).join(" | ")}</Note>
  </div>
)

export function Health({ reloadRef }: { reloadRef?: (f: () => void) => void }) {
  const { v, err, reload } = usePoll(useCallback(() => call("GET", "/api/health"), []))
  reloadRef?.(reload)
  return (
    <Card title="Health" text="One dot per layer. Healthy = checked now and fine. Not connected = exists but nothing uses it yet. Degraded = something is wrong. Unknown = cannot be checked from here.">
      <Btn label="Refresh health" onClick={reload} />
      <motion.div initial="h" animate="s" transition={{ staggerChildren: 0.06 }} className="space-y-2">
        {err && <Note>{"Health unavailable: " + err}</Note>}
        {v && [...v.layers.map((l: any) => <motion.div key={l.title} variants={{ h: { opacity: 0, x: -8 }, s: { opacity: 1, x: 0 } }}><HRow title={l.title} status={l.status} checks={l.checks} /></motion.div>),
          <motion.div key="agents" variants={{ h: { opacity: 0, x: -8 }, s: { opacity: 1, x: 0 } }}><HRow title="Agents" status={overall(v.agents)} checks={v.agents} /></motion.div>]}
      </motion.div>
    </Card>
  )
}
