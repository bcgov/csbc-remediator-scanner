import { motion } from "motion/react"
import { WARNINGS } from "@/lib/warnings"

export function Warnings() {
  return (
    <motion.aside initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4 }} whileHover={{ y: -3 }}
      role="status" className="rounded-lg border border-border border-warning bg-card p-5 shadow-sm">
      <strong>Dashboard data warnings ({WARNINGS.length})</strong>
      <p className="text-sm text-muted-foreground">These records can be incomplete. Invalid table rows are excluded.</p>
      <details><summary className="cursor-pointer text-sm">Show source diagnostics</summary>
        <ul className="mt-2 list-disc pl-5 text-sm">{WARNINGS.map((w) => <li key={w}>{w}</li>)}</ul>
      </details>
    </motion.aside>
  )
}
