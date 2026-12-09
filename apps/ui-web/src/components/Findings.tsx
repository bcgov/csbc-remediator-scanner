import { motion } from "motion/react"
import { useState } from "react"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { FindingsFilters } from "@/components/FindingsFilters"
import { Warnings } from "@/components/Warnings"
import { CountUp } from "@/components/CountUp"
import { useFindings } from "@/lib/useFindings"

const CHIPS = ["All", "Critical", "High", "Medium", "Low", "Unrated"]
const HEAD = ["Finding", "Application", "Recorded result", "Details / provenance"]

export function Findings() {
  const { rows, status, at, load } = useFindings()
  const [sev, setSev] = useState("All")
  const [q, setQ] = useState("")
  const [app, setApp] = useState("")
  const [res, setRes] = useState("")
  const uniq = (k: "app" | "verdict") => [...new Set(rows.map((r) => r[k]).filter(Boolean))].sort()
  const clear = () => { setQ(""); setSev("All"); setApp(""); setRes("") }
  const query = q.trim().toLowerCase()
  const shown = rows.filter((r) => (sev === "All" || r.rating === sev.toLowerCase()) && (!app || r.app === app) && (!res || r.verdict === res)
    && [r.label, r.app, r.verdict, r.summary].join(" ").toLowerCase().includes(query))
  return (
    <section className="space-y-4">
      <Warnings />
      <div className="flex flex-wrap items-center gap-2">
        <div className="mr-auto">
          <h2 className="text-xl font-bold">Findings</h2>
          <p className="text-sm text-muted-foreground">Review the recorded result and notes. Expand a row for its source. Unknown statuses keep their original label.</p>
        </div>
        <Button variant="outline" size="sm" onClick={load}>Refresh live findings</Button>
        {CHIPS.map((c) => (
          <Button key={c} size="sm" variant={sev === c ? "default" : "outline"} aria-pressed={sev === c} onClick={() => setSev(c)}>{c}</Button>
        ))}
      </div>
      <div className="grid grid-cols-2 gap-4 md:max-w-md">
        {([[shown.length, "findings shown"], [rows.length, "live findings"]] as const).map(([v, l], i) => (
          <motion.div key={l} initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.07 }} whileHover={{ y: -3 }}
            className="glass glass-hover rounded-lg border p-4 shadow-sm">
            <div className="text-3xl font-bold text-primary"><CountUp value={v} /></div>
            <div className="text-sm text-muted-foreground">{l}</div>
          </motion.div>
        ))}
      </div>
      <FindingsFilters {...{ q, setQ, app, setApp, res, setRes, clear }} apps={uniq("app")} results={uniq("verdict")} />
      <p role="status" aria-live="polite" className="text-sm text-muted-foreground">
        {status || shown.length + " of " + rows.length + " live findings shown"}{at && !status ? " · live from the scanner DB · " + at : ""}
      </p>
      <p className="font-bold">Finding records from application indexes</p>
      <div className="glass overflow-x-auto rounded-lg border">
        <table className="w-full text-left text-sm">
                    <thead><tr className="border-b border-border">{HEAD.map((h) => <th key={h} scope="col" className="px-3 py-2 font-bold">{h}</th>)}</tr></thead>
          <tbody>
              {shown.map((r, i) => (
                <motion.tr key={`${r.label}-${r.app}-${i}`} layout initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: Math.min(i, 12) * 0.03 }} className="border-b border-border/50 transition-colors hover:bg-accent">
                  <td className="px-3 py-2">{r.label}</td>
                  <td className="px-3 py-2">{r.app}</td>
                  <td className="px-3 py-2"><Badge variant="secondary">{r.verdict}</Badge></td>
                  <td className="px-3 py-2">{r.summary}</td>
                </motion.tr>
              ))}
            {!shown.length && !status && (
              <tr><td colSpan={4} className="px-3 py-4 text-muted-foreground">
                {rows.length ? "No matching records. Clear the filters to see all records." : "No finding records in application indexes."}
              </td></tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  )
}
