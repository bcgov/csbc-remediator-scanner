import { useCallback } from "react"
import { call } from "@/lib/api"
import { Btn, Card, Note, usePoll } from "./Kit"

const pairs = (m?: Record<string, unknown>) => Object.entries(m || {}).map(([k, v]) => k + "=" + v).join(", ") || "none"

export function Telemetry() {
  const { v, err, reload } = usePoll(useCallback(() => call("GET", "/api/metrics"), []))
  const days = v ? Object.keys(v.by_day).sort().reverse() : []
  return (
    <Card title="Telemetry" text="Per day and tool: runs, counts the tool reported, and verdicts. Credits have no source yet.">
      <Btn label="Refresh telemetry" onClick={reload} />
      {err && <Note>{"Telemetry unavailable: " + err}</Note>}
      {v && !days.length && <Note>No runs recorded yet.</Note>}
      {days.map((d) => <div key={d}><strong>{d}</strong>{Object.entries<any>(v.by_day[d]).map(([t, i]) => <Note key={t}>{t + ": runs " + i.runs + " | counts " + pairs(i.counts) + " | verdicts " + pairs(i.verdicts)}</Note>)}</div>)}
      {v && <Note>{"Credits: " + (v.credits === null ? "sin fuente todavía" : JSON.stringify(v.credits))}</Note>}
    </Card>
  )
}
