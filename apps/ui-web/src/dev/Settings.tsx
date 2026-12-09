import { useEffect, useState } from "react"
import { call } from "@/lib/api"
import { Btn, Card, Note, Out, Row, inp, useRun } from "./Kit"

export function Settings({ info, reload }: { info: Record<string, any> | null; reload: () => void }) {
  const [out, run] = useRun(), [vals, setVals] = useState<Record<string, string>>({})
  const cur: Record<string, unknown> = info?.settings || {}
  return (
    <Card title="Settings (DEV)" text="Saved in settings.json beside the data dir; read by the orchestrator's launcher, not by this page.">
      {!info && <Note>Could not read settings: /api/dev/info unavailable</Note>}
      {Object.entries(cur).map(([k, v]) => (
        <Row key={k}><strong>{k}</strong><span className="text-sm">{"current: " + v}</span>
          <input className={inp} type="number" value={vals[k] ?? String(v)} onChange={(e) => setVals({ ...vals, [k]: e.target.value })} />
          <Btn label="Save" onClick={async () => { await run(() => call("POST", "/api/dev/settings", { key: k, value: Number(vals[k] ?? v) })); setVals({}); reload() }} /></Row>
      ))}
      <Out out={out} />
    </Card>
  )
}

export function ResetApp() {
  const [out, run] = useRun(), [apps, setApps] = useState<any[]>([]), [app, setApp] = useState(""), [c, setC] = useState(""), [err, setErr] = useState("")
  useEffect(() => { call("GET", "/api/options").then((o) => setApps(o.apps.filter((a: any) => a.scannable)), (e) => setErr("Could not read the applications: " + e.message)) }, [])
  const id = app || apps[0]?.id || ""
  return (
    <Card title="Reset app state" text="Restarts the chosen application's lab container (synthetic data only). Type RESET to enable the button. It is refused while a task is running.">
      <Row><select className={inp} value={id} onChange={(e) => setApp(e.target.value)}>{apps.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}</select>
        <input className={inp} value={c} onChange={(e) => setC(e.target.value)} placeholder="RESET" autoComplete="off" />
        <Btn label="Reset app" disabled={c !== "RESET" || !id} onClick={async () => { await run(() => call("POST", "/api/dev/reset", { app_id: id, confirm: "RESET" })); setC("") }} /></Row>
      <Out out={err || out} />
    </Card>
  )
}
