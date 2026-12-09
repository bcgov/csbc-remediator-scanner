import { motion } from "motion/react"
import { useEffect, useState } from "react"
import { api, hasToken } from "@/lib/api"
import { ALL, DEV, SECTIONS, type View } from "@/lib/nav"

function Link({ v, active, go }: { v: View; active: boolean; go: (id: string) => void }) {
  return (
    <motion.a
      href={"#" + v.id}
      onClick={(e) => { e.preventDefault(); go(v.id) }}
      whileHover={{ x: 3 }}
      className={"relative flex items-center gap-2 rounded-md px-3 py-2 text-sm font-semibold " + (active ? "bg-accent text-foreground" : "text-foreground hover:bg-accent")}
    >
      {active && <motion.span layoutId="nav-active" className="absolute inset-y-0 left-0 w-1 rounded-full bg-primary" transition={{ type: "spring", stiffness: 400, damping: 34 }} />}
      {v.icon && <svg className="relative" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" dangerouslySetInnerHTML={{ __html: v.icon }} />}
      <span className="relative text-xs opacity-70" aria-hidden="true">{v.index}</span>
      <span className="relative">{v.label}</span>
    </motion.a>
  )
}

export function Sidebar({ view, go }: { view: string; go: (id: string) => void }) {
  const [dev, setDev] = useState(false)
  useEffect(() => { if (hasToken()) api("/api/dev/info").then(() => setDev(true), () => {}) }, [])
  const items = [...ALL.filter((v) => v.id !== "dev"), ...(dev ? [DEV] : [])]
  return (
    <>
    <nav aria-label="Dashboard views" className="glass sticky top-0 z-20 flex gap-1 overflow-x-auto border-b p-2 md:hidden">
      {items.map((v) => (
        <a key={v.id} href={"#" + v.id} aria-current={view === v.id ? "page" : undefined}
          onClick={(e) => { e.preventDefault(); go(v.id) }}
          className={"shrink-0 rounded-md px-3 py-2 text-xs font-semibold " + (view === v.id ? "bg-accent text-foreground" : "text-muted-foreground")}>{v.label}</a>
      ))}
    </nav>
    <aside className="sticky top-0 flex h-screen w-64 shrink-0 flex-col gap-4 glass border-r p-4 max-md:hidden">
      <div className="flex flex-col"><strong className="text-lg">CSBC Remediator Scanner</strong><small className="text-gold">Find. Prove. Fix.</small></div>
      <nav aria-label="Dashboard views" className="flex flex-1 flex-col gap-4">
        {SECTIONS.map(([title, views]) => (
          <div key={title} className="flex flex-col gap-1">
            <p className="px-3 text-xs font-bold uppercase tracking-wide text-muted-foreground">{title}</p>
            {views.map((v) => <Link key={v.id} v={v} active={view === v.id} go={go} />)}
          </div>
        ))}
        {dev && <Link v={DEV} active={view === "dev"} go={go} />}
      </nav>
      <div className="rounded-md border border-border p-3 text-xs text-muted-foreground">
        <span className="mb-1 inline-block rounded-md bg-badge px-2 py-0.5 font-bold text-foreground">Read-only snapshot</span>
        <p>No scanner execution.<br />No approvals or stage transitions.</p>
      </div>
    </aside>
    </>
  )
}
