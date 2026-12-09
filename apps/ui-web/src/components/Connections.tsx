import { useEffect, useState } from "react"
import { api } from "@/lib/api"
import { KINDS } from "@/lib/connections"
import { ConnectionCard } from "./ConnectionCard"

export function Connections() {
  const [models, setModels] = useState<any>(null)
  const [err, setErr] = useState("")
  useEffect(() => { api<any>("/api/dev/agent-models").then(setModels).catch((e) => setErr(String(e.message || e))) }, [])
  return (
    <section className="space-y-4">
      <div><h2 className="text-xl font-bold">05 Agents & Connections</h2><p className="text-muted-foreground">Live connections the scanner agents use. Each card runs one real check when you press its button.</p></div>
      {err && <p className="text-sm">{err}</p>}
      <div className="grid gap-4 md:grid-cols-2">{KINDS.map((k, i) => <ConnectionCard key={k.id} kind={k} i={i} models={err ? { selected: "", choices: [] } : models?.[k.agent]} />)}</div>
      <p className="text-sm text-muted-foreground">Connecting other agents requires an agreed result format and permission boundary; no other connection is activated by this page.</p>
    </section>
  )
}
