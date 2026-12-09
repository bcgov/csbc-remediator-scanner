import { AnimatePresence, motion } from "motion/react"
import { useEffect, useRef, useState } from "react"
import { api, post } from "@/lib/api"
import { LABELS, val_, type Kind } from "@/lib/connections"

const TONE: Record<string, string> = { ok: "bg-success text-background", bad: "bg-red-600 text-white", neutral: "bg-badge text-foreground" }
const DOT: Record<string, string> = { ok: "bg-success", bad: "bg-red-600", neutral: "bg-muted-foreground" }
const wait = (s: number) => new Promise((r) => setTimeout(r, s * 1000))

export function ConnectionCard({ kind, models, i }: { kind: Kind; models: any; i: number }) {
  const [badge, setBadge] = useState<[string, string]>(["neutral", "Loading…"])
  const [data, setData] = useState<any>(null)
  const [err, setErr] = useState("")
  const [busy, setBusy] = useState(false)
  const [actor, setActor] = useState("dashboard")
  const [model, setModel] = useState("")
  const [mstatus, setMstatus] = useState("")
  const [mbusy, setMbusy] = useState(false)
  const alive = useRef(true)

  const show = (d: any) => { setErr(""); setData(d); setBadge(LABELS[d.state] || ["bad", "Unknown state"]) }
  async function poll(first: any) {
    let d = first
    const t0 = Date.now()
    while (d.running && alive.current) {
      setBadge(["neutral", "Testing…" + (d.model ? " (model " + d.model + ")" : "") + " " + Math.round((Date.now() - t0) / 1000) + " s"])
      await wait(2)
      d = await api<any>(kind.api)
    }
    return d
  }
  useEffect(() => {
    alive.current = true
    api<any>(kind.api).then(poll).then(show).catch((e) => { setBadge(["bad", "Request failed"]); setErr("Could not load: " + (e.message || e)) })
    return () => { alive.current = false }
  }, [])
  useEffect(() => { if (models) setModel(models.selected) }, [models])

  async function test() {
    setBusy(true); setBadge(["neutral", "Testing…"])
    try { show(await poll({ running: true, ...(await post<any>(kind.api, { name: actor.trim() || "dashboard" })) })) } catch (e: any) { setBadge(["bad", "Request failed"]); setErr(String(e.message || e)) }
    setBusy(false)
  }
  async function pick(m: string) {
    setModel(m); setMbusy(true); setMstatus("Saving…")
    try { await post("/api/dev/agent-models", { name: actor.trim() || "dashboard", agent: kind.agent, model: m, confirm: true }); setMstatus("Saved. Test connection uses this model.") } catch (e: any) { setMstatus("Not saved: " + (e.message || e)) }
    setMbusy(false)
  }
  const field = "rounded-md border border-border bg-background px-2 py-1 text-sm"
  return (
    <motion.article initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4, delay: i * 0.12 }} className="glass glass-hover space-y-3 rounded-lg border p-5 text-sm shadow-sm">
      <div className="flex items-center justify-between gap-2"><h3 className="font-bold">{kind.title}</h3>
        <AnimatePresence mode="wait" initial={false}>
          <motion.span key={badge[1].startsWith("Testing") ? "t" : badge[1]} initial={{ opacity: 0, scale: 0.8 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0, scale: 0.8 }} transition={{ duration: 0.2 }} className={"inline-flex items-center gap-1.5 rounded-md px-2 py-0.5 text-xs font-bold " + TONE[badge[0]]}>
            <span className={"size-1.5 rounded-full " + DOT[badge[0]] + (badge[1].startsWith("Testing") || badge[1] === "Loading…" ? " animate-pulse" : "")} />{badge[1]}
          </motion.span>
        </AnimatePresence></div>
      <p>{kind.intro}</p>
      {err ? <p>{err}</p> : !data ? <p>Loading the last stored result…</p> : data.state === "never_tested" ? <p>No test recorded yet. Press Test connection (one real {kind.what}).</p> : (
        <div>
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">{kind.rows(data).map(([n, v]) => <div key={n} className="contents"><dt className="text-muted-foreground">{n}</dt><dd>{val_(v)}</dd></div>)}</dl>
          {data.evidence_path && <p>Evidence file: {data.evidence_path}</p>}
          {data.state !== "connected" && data.stderr_tail && <pre className="overflow-auto text-xs">{data.stderr_tail}</pre>}
        </div>)}
      <p><label>Model <select className={field} value={model} disabled={!models || mbusy} onChange={(e) => pick(e.target.value)}>
        {models ? models.choices.map((c: any) => <option key={c.id} value={c.id}>{c.label + (c.status && c.status !== "unknown" ? " (" + c.status + ")" : "")}</option>) : <option>Loading…</option>}</select></label> <span className="text-muted-foreground">{mstatus}</span></p>
      <p><label>Name <input className={field} value={actor} maxLength={64} onChange={(e) => setActor(e.target.value)} /></label> <button type="button" disabled={busy} onClick={test} className="rounded-md bg-primary px-3 py-1 font-bold text-primary-foreground disabled:opacity-50">Test connection</button></p>
      <p className="text-muted-foreground">{kind.note}</p>
    </motion.article>
  )
}
