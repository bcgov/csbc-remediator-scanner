import { AnimatePresence, MotionConfig, motion } from "motion/react"
import { useState } from "react"
import { AdminBoard } from "@/admin/AdminBoard"
import { Dev } from "@/dev/Dev"
import { Connections } from "@/components/Connections"
import { Evidence } from "@/components/Evidence"
import { Findings } from "@/components/Findings"
import { Knowledge } from "@/components/Knowledge"
import { Governance } from "@/components/Governance"
import { Header } from "@/components/Header"
import { Mission } from "@/components/Mission"
import { Overview } from "@/components/Overview"
import { Sidebar } from "@/components/Sidebar"
import { ALL } from "@/lib/nav"
import { useOverview } from "@/lib/useOverview"

const fromHash = () => (ALL.some((v) => v.id === location.hash.slice(1)) ? location.hash.slice(1) : "overview")

export function App() {
  const [view, setView] = useState(fromHash)
  const live = useOverview()
  const go = (id: string) => { history.replaceState(null, "", "#" + id); setView(id) }
  const label = ALL.find((v) => v.id === view)!
  if (location.hash.slice(1).split("&")[0] === "admin") return <MotionConfig reducedMotion="user"><AdminBoard /></MotionConfig>
  return (
    <MotionConfig reducedMotion="user">
      <div className="flex min-h-screen max-md:flex-col">
        <Sidebar view={view} go={go} />
        <div className="min-w-0 flex-1">
          <Header at={live?.at} view={view} />
          <main className="w-full px-8 py-6">
            <AnimatePresence mode="wait">
              <motion.div key={view} initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} transition={{ duration: 0.25 }}>
                {view === "overview" ? <Overview live={live} /> : view === "findings" ? <Findings /> : view === "mission" ? <Mission /> : view === "evidence" ? <Evidence /> : view === "connections" ? <Connections /> : view === "knowledge" ? <Knowledge /> : view === "governance" ? <Governance /> : view === "dev" ? <Dev /> : (
                  <section><h2 className="text-xl font-bold">{label.index} {label.label}</h2><p className="text-muted-foreground">Coming next.</p></section>
                )}
              </motion.div>
            </AnimatePresence>
          </main>
        </div>
      </div>
    </MotionConfig>
  )
}
