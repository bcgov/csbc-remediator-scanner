import { motion } from "motion/react"

const ITEMS = [
  ["FIND", "M12 5a7 7 0 1 0 0 14a7 7 0 0 0 0-14zM12 2v4M12 18v4M2 12h4M18 12h4", "Map the attack surface and triage by severity."],
  ["PROVE", "M5 13l4 4L19 7", "Test each hypothesis. No proof, no patch."],
  ["FIX", "M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z", "Patch, recheck with the same test, report."],
]

export function Intro() {
  return (
    <motion.article initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4, delay: 0.1 }} whileHover={{ y: -3 }} className="rounded-lg border border-border border-t-[3px] border-t-primary bg-card p-5 shadow-sm">
      <h3 className="font-bold">What CSBC Remediator Scanner does</h3>
      <p className="mt-2">An agentic app for security remediation. An AI agent assesses approved, running applications, proves each finding before any fix, and guides the remediation. Human-in-the-loop gates approve the scope, review the change and merge it. Still a prototype.</p>
      <ul className="mt-3 grid gap-2">
        {ITEMS.map(([label, path, text], i) => (
          <motion.li key={label} initial={{ opacity: 0, x: -12 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.25 + i * 0.1 }} className="flex items-center gap-2">
            <span aria-hidden="true" className="inline-flex size-8 flex-none items-center justify-center rounded-full bg-primary">
              <svg viewBox="0 0 24 24" className="size-5" fill="none" stroke="#fff" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d={path} /></svg>
            </span>
            <strong className="text-primary">{label}</strong> — {text}
          </motion.li>
        ))}
      </ul>
    </motion.article>
  )
}
