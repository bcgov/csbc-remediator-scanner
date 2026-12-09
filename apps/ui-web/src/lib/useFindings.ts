import { useCallback, useEffect, useState } from "react"
import { api, hasToken } from "@/lib/api"

export type Row = { label: string; app: string; verdict: string; summary: string; rating: string }
type Task = { id: string; app?: string }
type Detail = { findings?: { label: string; verdict: string; summary: string; rating?: string; severity?: string }[] }

// Rating comes only from the finding data; a finding without one stays "unrated".
const rated = (f: { rating?: string; severity?: string }) => {
  const m = /^(critical|high|medium|low)$/i.exec(String(f.rating || f.severity || "").trim())
  return m ? m[1].toLowerCase() : "unrated"
}

export function useFindings() {
  const [rows, setRows] = useState<Row[]>([])
  const [status, setStatus] = useState("")
  const [at, setAt] = useState("")
  const load = useCallback(async () => {
    if (!hasToken()) return setStatus("No token: open the scanner URL to see live findings.")
    setStatus("Loading live findings...")
    try {
      const tasks = await api<Task[]>("/api/tasks")
      const top = tasks.slice(0, 25)
      const details = await Promise.all(top.map((t) => api<Detail>("/api/tasks/" + t.id)))
      setRows(details.flatMap((d, i) => (d.findings || []).map((f) => ({
        label: f.label, app: top[i].app || "", verdict: f.verdict, summary: f.summary + " (task " + top[i].id + ")", rating: rated(f),
      }))))
      setAt(new Date().toLocaleTimeString())
      setStatus("")
    } catch (e) { setStatus("Live findings unavailable: " + (e as Error).message) }
  }, [])
  useEffect(() => { load() }, [load])
  return { rows, status, at, load }
}
