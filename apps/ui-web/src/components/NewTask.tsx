import { useEffect, useRef, useState } from "react"
import { api, post } from "@/lib/api"

type Opt = {
  sources: { id: string; label: string; badge?: string; enabled: boolean }[]
  apps: { id: string; name: string; source: string; scannable: boolean; live?: boolean }[]
  planners: string[]; agents?: { planner: string; label: string; model?: string; connected: boolean }[]
}
const LABEL: Record<string, string> = { demo: "Demo", copilot: "Copilot (leaves this machine)", local: "Local models (Spark GPU)", claude: "Claude (leaves this machine)" }
const DISCLOSURE = " I confirm I am authorized to assess this application. Security checks will run against it and the results will be recorded under my name."
const fld = "rounded border border-border bg-field px-2 py-1 text-sm"

function plannerLabel(o: Opt, n: string) {
  const a = o.agents?.find((x) => x.planner === n)
  if (!a) return LABEL[n] || n
  return (a.connected ? "\u{1F7E2} " : "\u26AA ") + a.label + " \u00b7 " + (a.model || "?") + " \u00b7 " + (a.connected ? "Connected" : "Not connected") + (n === "copilot" || n === "claude" ? ", leaves this machine" : "")
}
const appLabel = (a: Opt["apps"][number]) => (a.live === true ? "\u{1F7E2} " : a.live === false ? "\u26AA " : "") + a.name + (a.scannable ? "" : " (not available yet)") + (a.live === false ? " (tunnel down)" : "")

export function NewTask({ open, onClose }: { open: boolean; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  const [o, setO] = useState<Opt>(), [err, setErr] = useState("")
  const [src, setSrc] = useState(""), [app, setApp] = useState(""), [pl, setPl] = useState(""), [name, setName] = useState("")
  const [ok, setOk] = useState(false), [c1, setC1] = useState(false), [c2, setC2] = useState(false), [msg, setMsg] = useState(""), [busy, setBusy] = useState(false)
  useEffect(() => { const d = ref.current; if (d && open && !d.open) d.showModal(); if (d && !open && d.open) d.close() }, [open])
  useEffect(() => {
    if (!open || o) return
    api<Opt>("/api/options").then((x) => {
      setO(x); const s = x.sources.find((i) => i.enabled)?.id || ""; setSrc(s)
      setPl(x.planners.find((n) => { const a = x.agents?.find((g) => g.planner === n); return !a || a.connected || n === "demo" }) || "")
    }).catch((e) => setErr("Launch is unavailable: " + e.message))
  }, [open, o])
  const apps = (o?.apps || []).filter((a) => a.source === src)
  const pick = apps.some((a) => a.id === app && a.scannable && a.live !== false) ? app : apps.find((a) => a.scannable && a.live !== false)?.id || ""
  const go = async () => {
    if (!pick) return setMsg("Not started: choose an available application.")
    if (!ok || !name.trim()) return setMsg("Not started: accept the disclosure and type your name.")
    setBusy(true); setMsg("Launching...")
    try {
      const made = await post<{ id: string; status: string }>("/api/tasks", { app_id: pick, planner: pl, consent_copilot: pl === "copilot" && c1, consent_claude: pl === "claude" && c2, executor_name: name.trim(), disclosure_accepted: true })
      setMsg("Started task " + String(made.id).slice(0, 8) + " (" + made.status + ")."); setOk(false); setC1(false); setC2(false); onClose()
    } catch (e) { setMsg("Not started: " + (e as Error).message) }
    setBusy(false)
  }
  return (
    <dialog ref={ref} aria-label="Launch a task" onClose={onClose} onClick={(e) => e.target === ref.current && onClose()} className="glass m-auto w-[min(56rem,92vw)] rounded-lg border p-5 text-foreground backdrop:bg-black/50">
      <div className="mb-2 flex justify-between"><h3 className="font-bold">Launch a task</h3><button onClick={onClose} className={fld}>Close</button></div>
      {err ? <p className="text-sm text-muted-foreground">{err}</p> : !o ? <p className="text-sm">Loading...</p> : (
        <div className="space-y-3 text-sm">
          <p className="text-muted-foreground">Pick an application. The agent decides which checks to run. Nothing here approves a real target.</p>
          <div className="flex flex-wrap items-center gap-3">
            <label>Source <select value={src} onChange={(e) => setSrc(e.target.value)} className={fld}>{o.sources.map((s) => <option key={s.id} value={s.id} disabled={!s.enabled}>{s.label + (s.badge ? " (" + s.badge + ")" : "")}</option>)}</select></label>
            <label>Application <select value={pick} onChange={(e) => setApp(e.target.value)} className={fld}>{apps.map((a) => <option key={a.id} value={a.id} disabled={!a.scannable || a.live === false}>{appLabel(a)}</option>)}</select></label>
            <label>Planner <select value={pl} onChange={(e) => setPl(e.target.value)} className={fld}>{o.planners.map((n) => { const a = o.agents?.find((g) => g.planner === n); return <option key={n} value={n} disabled={!!a && !a.connected && n !== "demo"}>{plannerLabel(o, n)}</option> })}</select></label>
            <input value={name} onChange={(e) => setName(e.target.value)} maxLength={64} autoComplete="off" placeholder="Your name" className={fld} />
            <button disabled={busy} onClick={go} className={fld + " transition-transform active:scale-95 disabled:opacity-50"}>Launch</button>
          </div>
          <label className="block"><input type="checkbox" checked={ok} onChange={(e) => setOk(e.target.checked)} />{DISCLOSURE}</label>
          {pl === "copilot" && <label className="block"><input type="checkbox" checked={c1} onChange={(e) => setC1(e.target.checked)} /> I consent to send this task's goal and graph to GitHub Copilot. They leave this machine.</label>}
          {pl === "claude" && <label className="block"><input type="checkbox" checked={c2} onChange={(e) => setC2(e.target.checked)} /> I consent to send this task's goal and graph to Anthropic (Claude CLI login). They leave this machine.</label>}
          {msg && <p className="text-muted-foreground">{msg}</p>}
        </div>
      )}
    </dialog>
  )
}
