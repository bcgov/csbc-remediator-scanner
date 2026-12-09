import { useState } from "react"
import { Button } from "@/components/ui/button"
import { hasToken } from "@/lib/api"

export function Header({ at, view }: { at?: string; view?: string }) {
  const [light, setLight] = useState(document.documentElement.dataset.theme === "light")
  const toggle = () => {
    const next = !light
    document.documentElement.classList.add("theme-fade")
    document.documentElement.dataset.theme = next ? "light" : "dark"
    setLight(next)
    setTimeout(() => document.documentElement.classList.remove("theme-fade"), 400)
    try { localStorage.setItem("csbc-theme", next ? "light" : "dark") } catch { /* storage unavailable: theme applies for this page only */ }
  }
  const line = at ? (view === "findings" ? "Findings: live from the scanner DB · " : view === "evidence" ? "Evidence & Tests: task diagrams from the scanner · " : view === "connections" ? "Agents & Connections: live checks from the scanner · " : view === "knowledge" ? "Knowledge Health: static snapshot of the dashboard page · " : view === "governance" ? "Governance Metrics: static snapshot of the dashboard page · " : view === "dev" ? "99 DEV: developer tools for the local engine · " : view === "mission" ? "Mission Control: live tasks from the scanner · " : "Overview: live from the scanner · ") + at : hasToken() ? "Loading live data..." : "No token: open the scanner URL to see live data."
  return (
    <header className="glass sticky top-0 z-10 flex flex-wrap items-start justify-between gap-4 border-b border-border px-8 py-5">
      <div>
        <p className="text-xs font-bold uppercase tracking-wide text-muted-foreground">Operations workspace</p>
        <h1 className="text-2xl font-bold">CSBC Remediator Scanner <span className="text-base font-normal text-gold">Find. Prove. Fix.</span></h1>
        <p className="text-sm text-muted-foreground">{line}</p>
      </div>
      <div className="flex gap-2">
        <Button variant="outline" onClick={toggle}>{light ? "Dark theme" : "Light theme"}</Button>
        <Button variant="outline" onClick={() => window.print()}>Print / Save PDF</Button>
      </div>
    </header>
  )
}
