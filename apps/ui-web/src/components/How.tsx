import { motion } from "motion/react"
import diagram from "@/assets/find-prove-fix.svg"

export function How() {
  return (
    <motion.section initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4, delay: 0.2 }} className="rounded-lg border border-border bg-card p-5 shadow-sm">
      <h3 className="font-bold">How it works</h3>
      <p className="mb-3 text-sm text-muted-foreground">Find. Prove. Fix. Every step needs a record; people approve, accept and merge.</p>
      <img src={diagram} alt="How it works: Find, Prove, Fix" className="w-full" />
    </motion.section>
  )
}
