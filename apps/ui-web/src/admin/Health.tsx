import { motion } from "motion/react"
import { HealthDot, Note, Table, safe, type Colour } from "./Ui"

export type Item = { name: string; status: string; detail?: string }
export type Layer = { id: string; title: string; status: string; checks: Item[]; files: any[] }
const ORDER: Colour[] = ["degraded", "not_connected", "unknown", "healthy"]

export function Strip({ layers, agents }: { layers: Layer[]; agents: Item[] }) {
  const worst = ORDER.find((s) => agents.some((a) => safe(a.status) === s)) || "unknown"
  const items = [...layers.map((l) => ({ title: l.title, status: l.status })), { title: "Agents", status: worst }]
  return (
    <ul className="my-2 flex flex-wrap gap-x-6 gap-y-3">
      {items.map((i, idx) => <motion.li key={i.title} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: idx * 0.06 }} whileHover={{ y: -3 }} className="glass glass-hover rounded-lg border px-3 py-2"><strong>{i.title}</strong><br /><HealthDot status={i.status} /></motion.li>)}
    </ul>
  )
}

export const LayerHealth = ({ layer }: { layer: Layer }) => (
  <div>
    <h3 className="font-bold">Status</h3>
    <p><HealthDot status={layer.status} /></p>
    {layer.checks.length ? <Table heads={["Check", "Status", "Detail"]} rows={layer.checks.map((c) => [c.name, <HealthDot status={c.status} />, c.detail || ""])} /> : <Note>No checks reported.</Note>}
  </div>
)

export const Agents = ({ agents }: { agents: Item[] }) => (
  <div>
    <h3 className="font-bold">Agents</h3>
    {agents.length ? <Table heads={["Agent", "Status", "Detail"]} rows={agents.map((a) => [a.name, <HealthDot status={a.status} />, a.detail || ""])} /> : <Note>No agents reported.</Note>}
  </div>
)
