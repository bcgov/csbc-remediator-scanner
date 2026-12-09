import { motion } from "motion/react"
import type { ReactNode } from "react"

export type Colour = "healthy" | "not_connected" | "degraded" | "unknown"
export const COLOURS: Colour[] = ["healthy", "not_connected", "degraded", "unknown"]
const DOT: Record<Colour, string> = { healthy: "bg-emerald-500", not_connected: "bg-zinc-400", degraded: "bg-amber-500", unknown: "bg-zinc-500" }

export const humanize = (w: unknown) => String(w).replaceAll("_", " ")
export const orDash = (v: unknown) => (v === null || v === undefined || v === "" ? "-" : String(v))
export const safe = (s: string): Colour => (COLOURS.includes(s as Colour) ? (s as Colour) : "unknown")

export const Dot = ({ colour, label }: { colour: Colour; label: string }) => (
  <span className="inline-flex items-center gap-2 whitespace-nowrap capitalize">
    <motion.span aria-hidden animate={{ opacity: [1, 0.45, 1], scale: [1, 1.2, 1] }} transition={{ duration: 2.4, repeat: Infinity, ease: "easeInOut" }} className={"inline-block size-3 rounded-full " + DOT[colour]} />{humanize(label)}
  </span>
)
export const HealthDot = ({ status }: { status: string }) => <Dot colour={safe(status)} label={safe(status)} />
export const Note = ({ children, className = "" }: { children: ReactNode; className?: string }) => <p className={"text-sm text-muted-foreground " + className}>{children}</p>
export const Err = ({ children }: { children: ReactNode }) => <p role="alert" className="font-bold text-red-500">{children}</p>

export function Table({ heads, rows }: { heads: string[]; rows: ReactNode[][] }) {
  return (
    <div className="my-2 overflow-x-auto">
      <table className="w-full border-collapse text-sm">
        <thead><tr>{heads.map((h) => <th key={h} className="border border-border bg-muted/40 px-2 py-1 text-left">{h}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => <motion.tr key={i} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: Math.min(i, 12) * 0.04 }} className="transition-colors hover:bg-gold/10">{r.map((c, j) => <td key={j} className="border border-border px-2 py-1">{c}</td>)}</motion.tr>)}</tbody>
      </table>
    </div>
  )
}
