import { AnimatePresence, motion } from "motion/react"
import { useCallback, useEffect, useRef, useState } from "react"
import { api, hasToken } from "@/lib/api"
import { CountUp } from "@/components/CountUp"
import { Diagrams } from "./Diagrams"
import { Files } from "./Files"
import { Agents, LayerHealth, Strip, type Layer } from "./Health"
import { Preapprovals } from "./Preapprovals"
import { Err, Note } from "./Ui"
import { Verifications } from "./Verifications"

const LAYERS = ["Identity", "Workflow", "Knowledge", "Capabilities", "Governance"]
const NO_TOKEN = 'No access token found. Open the URL that "python3 -m runtime serve" printed, including the part after #.'
const find = (ls: Layer[], tab: string): Layer => ls.find((l) => l.id.toLowerCase() === tab.toLowerCase() || l.title.toLowerCase() === tab.toLowerCase()) || { id: tab, title: tab, status: "unknown", checks: [], files: [] }
const isVerify = (a: any) => a.tool === "verify_candidate"

export function AdminBoard() {
  const [tab, setTab] = useState("Overview")
  const [light, setLight] = useState(localStorage.getItem("csbc-theme") === "light")
  const [d, setD] = useState<any>(null)
  const [err, setErr] = useState(hasToken() ? "" : NO_TOKEN)
  const busy = useRef(false)
  const load = useCallback(async () => {
    if (!hasToken()) return
    try {
      const [health, files, approvals, options, pending] = await Promise.all([api<any>("/api/health"), api<any>("/api/admin/layers"), api<any>("/api/admin/preapprovals"), api<any>("/api/options"), api<any[]>("/api/approvals?status=pending")])
      setD({ health, files, approvals, options, waiting: pending.filter(isVerify) }); setErr("")
    } catch (e) { setErr((e as Error).message) }
  }, [])
  useEffect(() => {
    load()
    const t = setInterval(() => { if (!document.hidden && !busy.current && !document.querySelector("#admin-verifications :focus, #admin-verifications input:checked")) load() }, 10000)
    return () => clearInterval(t)
  }, [load])
  const TABS = ["Overview", "Verifications", ...(d ? d.health.layers.filter((l: Layer) => l.id !== "operations").map((l: Layer) => l.title) : LAYERS)]
  const toggle = () => { document.documentElement.dataset.theme = light ? "dark" : "light"; localStorage.setItem("csbc-theme", light ? "dark" : "light"); setLight(!light) }
  const body = err ? <Err>{err}</Err> : !d ? <Note>Loading...</Note> : tab === "Overview" ? (
    <><Strip layers={d.health.layers} agents={d.health.agents} /><Note className="waiting"><CountUp value={d.waiting.length} />{" verifications are waiting for your approval."}</Note><Agents agents={d.health.agents} /></>
  ) : tab === "Verifications" ? <div id="admin-verifications"><Verifications items={d.waiting} onDone={load} /></div> : (
    <><LayerHealth layer={find(d.health.layers, tab)} /><Files layer={find(d.files.layers, tab)} onDone={load} />
      {tab === "Governance" && <Preapprovals data={d.approvals} apps={d.options.apps || []} onDone={load} />}</>
  )
  return (
    <div className="min-h-screen">
      <header className="glass sticky top-0 z-10 flex flex-wrap items-center gap-3 border-b-4 border-gold px-8 py-4">
        <b className="text-lg">CSBC Remediator Scanner · Admin</b><span className="flex-1" />
        <button type="button" onClick={load} className="rounded border border-border px-3 py-1">Refresh</button>
        <button type="button" onClick={toggle} className="rounded border border-border px-3 py-1">{light ? "Dark mode" : "Light mode"}</button>
      </header>
      <nav role="tablist" aria-label="Layers" className="flex flex-wrap gap-1 px-8 pt-4">
        {TABS.map((t) => (
          <button key={t} type="button" role="tab" aria-selected={t === tab} onClick={() => setTab(t)} className="relative rounded-t-md px-4 py-2">
            {t === tab && <motion.span layoutId="admin-tab" className="absolute inset-0 rounded-t-md bg-primary" />}
            <span className={"relative " + (t === tab ? "text-primary-foreground" : "")}>{t}</span>
          </button>
        ))}
      </nav>
      <main className="glass mx-8 mb-8 rounded-xl border p-5">
        <AnimatePresence mode="wait">
          <motion.section key={tab} role="tabpanel" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.2 }}>
            <h2 className="mb-2 text-xl font-bold">{tab}</h2>{body}<Diagrams tab={tab} />
          </motion.section>
        </AnimatePresence>
      </main>
    </div>
  )
}
