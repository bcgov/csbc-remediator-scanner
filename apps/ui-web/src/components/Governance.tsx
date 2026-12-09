import { motion } from "motion/react"
import { useEffect, useState } from "react"
import { staticPage } from "@/lib/api"
import { CountUp } from "@/components/CountUp"
import { DomNode } from "@/components/DomNode"
import { Stat } from "@/components/Stat"
import { Warnings } from "@/components/Warnings"

const text = (e: Element | null) => e?.textContent?.replace(/\s+/g, " ").trim() ?? ""

export function Governance() {
  const [sec, setSec] = useState<Element | null>(null)
  const [err, setErr] = useState("")
  const [q, setQ] = useState("")
  const [touched, setTouched] = useState(false)
  useEffect(() => { staticPage().then((d) => setSec(d.getElementById("governance"))).catch((e) => setErr("Governance Metrics unavailable: " + e.message)) }, [])
  if (!sec) return <section className="space-y-4"><Warnings /><h2 className="text-xl font-bold">Governance Metrics</h2><p className="text-muted-foreground">{err || "Loading..."}</p></section>
  const all = [...sec.querySelectorAll("tr[data-record]")]
  const lq = q.trim().toLowerCase()
  const rows = all.filter((r) => text(r).toLowerCase().includes(lq))
  const table = sec.querySelector("table")!
  return (
    <section className="space-y-4">
      <Warnings />
      <h2 className="text-xl font-bold">{text(sec.querySelector("h2"))}</h2>
      <p className="text-muted-foreground">{text(sec.querySelector(".note"))}</p>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[...sec.querySelectorAll(".stat")].map((s, i) => <Stat key={i} i={i} value={Number(text(s.querySelector(".n")))} label={text(s.querySelector(".label"))} />)}
      </div>
      <div className="glass flex flex-wrap items-end gap-3 rounded-lg border p-4">
        <label className="text-sm">Search records<input type="search" value={q} onChange={(e) => { setQ(e.target.value); setTouched(true) }} placeholder="Search this view" autoComplete="off" className="mt-1 block rounded-md border border-border bg-card px-2 py-1" /></label>
        <button type="button" className="rounded-md border border-border px-3 py-1 text-sm" onClick={() => { setQ(""); setTouched(true) }}>Clear filters</button>
      </div>
      <p role="status" aria-live="polite" className="text-sm text-muted-foreground">{touched ? <><b className="text-foreground"><CountUp value={rows.length} /></b>{" of " + all.length + " records shown"}</> : all.length + " records"}</p>
      <div className="glass overflow-x-auto rounded-lg border" role="region" aria-label={text(table.querySelector("caption"))} tabIndex={0}>
        <table className="w-full text-left text-sm">
          <caption className="sr-only">{text(table.querySelector("caption"))}</caption>
          <thead><tr>{[...table.querySelectorAll("th")].map((h, i) => <th key={i} scope="col" className="px-3 py-2 text-xs uppercase text-muted-foreground">{text(h)}</th>)}</tr></thead>
          <tbody>
            {rows.map((r, i) => (
              <motion.tr key={i} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: Math.min(i, 12) * 0.03 }} className="border-t border-border align-top">
                {[...r.children].map((c, j) => <td key={j} className="px-3 py-2"><DomNode n={c} /></td>)}
              </motion.tr>
            ))}
          </tbody>
        </table>
      </div>
      {lq && rows.length === 0 && all.length > 0 && <p className="text-muted-foreground">No matching records. Clear the filters to see all records.</p>}
    </section>
  )
}
