import { motion } from "motion/react"
import { CountUp } from "@/components/CountUp"

export function Stat({ value, label, grey, i }: { value: number; label: string; grey?: boolean; i: number }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: grey ? 0.55 : 1, y: 0 }}
      transition={{ duration: 0.4, delay: i * 0.07 }}
      whileHover={{ y: -4 }}
      className={"glass glass-hover rounded-lg border p-5 shadow-sm " + (grey ? "border-dashed" : "border-border")}
    >
      <div className="text-4xl font-bold text-primary">{grey ? "—" : <CountUp value={value} />}</div>
      <div className="text-sm text-muted-foreground">{label}</div>
      {grey && <div className="mt-1 text-xs text-muted-foreground">Not available yet</div>}
    </motion.div>
  )
}
