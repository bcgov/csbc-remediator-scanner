import { AnimatePresence, motion } from "motion/react"
import { Stat } from "@/components/Stat"
import { How } from "@/components/How"
import { Cards } from "@/components/Cards"
import { Intro } from "@/components/Intro"
import { type Live } from "@/lib/useOverview"
import { Warnings } from "@/components/Warnings"
import { APPS_TRACKED } from "@/lib/warnings"

const pop = (i: number) => ({ initial: { opacity: 0, y: 16 }, animate: { opacity: 1, y: 0 }, transition: { duration: 0.4, delay: i * 0.08 }, whileHover: { y: -3 } })
const card = "rounded-lg border border-border bg-card p-5 shadow-sm"

export function Overview({ live }: { live: Live }) {
  const stats: [number, string, boolean?][] = [
    [live?.active ?? 0, "active tasks", !live], [live?.confirmed ?? 0, "unique confirmed findings", !live], [live?.pending ?? 0, "approvals pending", !live],
    [APPS_TRACKED, "applications tracked"], [0, "Token usage", true], [0, "Traffic", true], [0, "Asset sync", true],
  ]
  return (
    <section className="space-y-5">
      <Warnings />
      <div>
        <h2 className="text-xl font-bold">Assessment overview</h2>
        <p className="text-sm text-muted-foreground">Recorded data from this repository. Historical records are not a current assessment or a production-readiness claim.</p>
      </div>
      <Intro />
      <How />
      <div className="grid gap-4 grid-cols-2 md:grid-cols-4 2xl:grid-cols-7">
        {stats.map(([v, l, g], i) => <Stat key={l} value={v} label={l} grey={g} i={i} />)}
      </div>
      <Cards />
      <motion.article {...pop(3)} className={card}>
        <h3 className="mb-3 font-bold">Activity feed</h3>
        <ul className="space-y-1 text-sm">
          <AnimatePresence initial={false}>
            {(live?.events || []).map((e) => (
              <motion.li key={e.at + e.kind + e.message.length} initial={{ opacity: 0, x: -12 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0 }} layout>
                {new Date(e.at * 1000).toLocaleTimeString() + "  " + e.kind.replace(/_/g, " ")}
              </motion.li>
            ))}
          </AnimatePresence>
          {live && !live.events.length && <li className="text-muted-foreground">No decision events recorded yet.</li>}
        </ul>
      </motion.article>
    </section>
  )
}
