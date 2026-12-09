import { motion } from "motion/react"

const OUTCOMES: [string, number][] = [["open", 5], ["confirmed (live, 2026-11-04)", 2], ["not-started", 2], ["candidate, unverified", 2], ["fixed", 1], ["partial", 1], ["patched, pr open (2026-11-04)", 1], ["confirmed (garage 2.0)", 1]]
const BOUNDS = [
  "This file sends no network requests and contains no remote assets.",
  "Sources are run tables, app indexes, optional asset/lesson registries, the governance change log and allowlisted local run metadata.",
  "Missing measurements stay unavailable. No readiness score or cost estimate is generated.",
  "Permissions, owner acceptance and stage verification remain separate.",
]
const card = "rounded-lg border border-border bg-card p-5 shadow-sm"
const pop = (i: number) => ({ initial: { opacity: 0, y: 16 }, animate: { opacity: 1, y: 0 }, transition: { duration: 0.4, delay: 0.3 + i * 0.1 }, whileHover: { y: -3 } })

export function Cards() {
  return (
    <div className="grid gap-4 md:grid-cols-2">
      <motion.article {...pop(0)} className={card}>
        <h3 className="font-bold">Recorded finding outcomes</h3>
        <p className="text-sm text-muted-foreground">Labels come from app indexes. They do not measure severity, scan coverage or confirmed vulnerabilities.</p>
        <ul className="mt-2 space-y-1 text-sm">{OUTCOMES.map(([r, n]) => <li key={r} className="flex items-center justify-between"><span className="rounded-md bg-badge px-2 py-0.5">{r}</span><strong>{n}</strong></li>)}</ul>
      </motion.article>
      <motion.article {...pop(1)} className={card}>
        <div className="flex items-center justify-between"><h3 className="font-bold">Data boundaries</h3><span className="rounded-md bg-badge px-2 py-0.5 text-xs">Local only</span></div>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">{BOUNDS.map((b) => <li key={b}>{b}</li>)}</ul>
      </motion.article>
    </div>
  )
}
