import { motion } from "motion/react"
import { useEffect, useMemo, useState } from "react"
import { staticPage } from "@/lib/api"
import { CountUp } from "@/components/CountUp"
import { DomNode } from "@/components/DomNode"
import { Warnings } from "@/components/Warnings"

const text = (e: Element | null) => e?.textContent?.replace(/\s+/g, " ").trim() ?? ""

function Table({ t, q, app }: { t: Element; q: string; app: string }) {
  const rows = [...t.querySelectorAll("tbody tr")]
  const show = (r: Element) => r.hasAttribute("data-record") ? (!q || text(r).toLowerCase().includes(q)) && (!app || r.getAttribute("data-app") === app) : true
  return (
    <div className="glass overflow-x-auto rounded-lg border" role="region" aria-label={text(t.querySelector("caption"))} tabIndex={0}>
      <table className="w-full text-left text-sm">
        <caption className="sr-only">{text(t.querySelector("caption"))}</caption>
        <thead><tr>{[...t.querySelectorAll("th")].map((h, i) => <th key={i} scope="col" className="px-3 py-2 text-xs uppercase text-muted-foreground">{text(h)}</th>)}</tr></thead>
        <tbody>
          {rows.filter(show).map((r, i) => (
            <motion.tr key={i} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: Math.min(i, 12) * 0.03 }} className="border-t border-border align-top">
              {[...r.children].map((c, j) => <td key={j} colSpan={Number(c.getAttribute("colspan") || 1)} className={"px-3 py-2" + (c.classList.contains("empty") ? " text-muted-foreground" : "")}><DomNode n={c} /></td>)}
            </motion.tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function Knowledge() {
  const [sec, setSec] = useState<Element | null>(null)
  const [err, setErr] = useState("")
  const [q, setQ] = useState("")
  const [app, setApp] = useState("")
  useEffect(() => { staticPage().then((d) => setSec(d.getElementById("knowledge"))).catch((e) => setErr("Knowledge Health unavailable: " + e.message)) }, [])
  const apps = useMemo(() => [...(sec?.querySelectorAll("[data-app-filter] option") ?? [])].slice(1).map((o) => o.getAttribute("value") ?? ""), [sec])
  const all = [...(sec?.querySelectorAll("tr[data-record]") ?? [])]
  const lq = q.trim().toLowerCase()
  const shown = all.filter((r) => text(r).toLowerCase().includes(lq) && (!app || r.getAttribute("data-app") === app)).length
  const filtered = !!(lq || app)
  if (!sec) return <section className="space-y-4"><Warnings /><h2 className="text-xl font-bold">Knowledge Health</h2><p className="text-muted-foreground">{err || "Loading..."}</p></section>
  return (
    <section className="space-y-4">
      <Warnings />
      <h2 className="text-xl font-bold">{text(sec.querySelector("h2"))}</h2>
      <p className="text-muted-foreground">{text(sec.querySelector(".note"))}</p>
      <div className="glass flex flex-wrap items-end gap-3 rounded-lg border p-4">
        <label className="text-sm">Search records<input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search this view" autoComplete="off" className="mt-1 block rounded-md border border-border bg-card px-2 py-1" /></label>
        <label className="text-sm">Application<select value={app} onChange={(e) => setApp(e.target.value)} className="mt-1 block rounded-md border border-border bg-card px-2 py-1"><option value="">All applications</option>{apps.map((a) => <option key={a} value={a}>{a}</option>)}</select></label>
        <button type="button" className="rounded-md border border-border px-3 py-1 text-sm" onClick={() => { setQ(""); setApp("") }}>Clear filters</button>
      </div>
      <p role="status" aria-live="polite" className="text-sm text-muted-foreground"><b className="text-foreground"><CountUp value={shown} /></b>{" of " + all.length + " records shown"}</p>
      {[...sec.children].filter((c) => c.matches(".table-wrap, h3, p.note")).map((c, i) => c.matches("h3") ? <h3 key={i} className="pt-2 font-bold">{text(c)}</h3> : c.matches("p") ? <p key={i} className="text-sm text-muted-foreground">{text(c)}</p> : <Table key={i} t={c.querySelector("table")!} q={lq} app={app} />)}
      <footer className="text-xs text-muted-foreground">Not tracked yet (see ops/README.md): task completion rate, cost tracking, average execution time, readiness score, skill usage. This dashboard never estimates a missing value.</footer>
      {filtered && shown === 0 && all.length > 0 && <p className="text-muted-foreground">No matching records. Clear the filters to see all records.</p>}
    </section>
  )
}
