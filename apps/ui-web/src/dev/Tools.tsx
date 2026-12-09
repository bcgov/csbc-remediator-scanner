import { useEffect, useState } from "react"
import { api, call } from "@/lib/api"
import { Btn, Card, Out, Row, inp, useRun } from "./Kit"

const name = (v: string, set: (s: string) => void, ph = "your name") => <input className={inp} value={v} onChange={(e) => set(e.target.value)} placeholder={ph} autoComplete="off" maxLength={64} />

export function Lab({ fixtures }: { fixtures: string[] }) {
  const [out, run] = useRun(), [goal, setGoal] = useState(""), [fx, setFx] = useState(""), [lab, setLab] = useState("")
  return (
    <Card title="Launch with a lab container" text="Raw launch for development: a goal, a fixture and a lab container name. The user screen launches from the portfolio instead (config/portfolio.json).">
      <Row>{name(goal, setGoal, "goal")}
        <select className={inp} value={fx || fixtures[0]} onChange={(e) => setFx(e.target.value)}>{fixtures.map((f) => <option key={f}>{f}</option>)}</select>
        {name(lab, setLab, "lab container")}
        <Btn label="Launch" onClick={() => run(() => call("POST", "/api/tasks", { goal: goal.trim(), planner: "demo", fixture: fx || fixtures[0], lab_container: lab.trim() || undefined }))} /></Row>
      <Out out={out} />
    </Card>
  )
}

export function Authorize({ after }: { after: () => void }) {
  const [out, run] = useRun(), [who, setWho] = useState("")
  useEffect(() => { call("GET", "/api/admin/preapprovals").then((r) => { const l = (r.entries || []).map((e: any) => e.approver).filter(Boolean).pop(); if (l) setWho((w) => w || l) }, () => {}) }, [])
  return (
    <Card title="Authorize all" text="One click for the owner. Type your name, press the button, and it pre-approves tools for the scannable applications (7 days). It writes the same records and audit log as the Admin web. It does not accept layer files: accept them one by one in the Admin web.">
      <Row>{name(who, setWho)}<Btn label="Authorize all" onClick={async () => { await run(() => call("POST", "/api/dev/authorize-all", { name: who.trim(), confirm: true })); after() }} /></Row><Out out={out} />
    </Card>
  )
}

export const Admin = () => (
  <Card title="Admin web" text="A separate page with one panel per layer (Identity, Workflow, Knowledge, Capabilities, Governance), where the owner pre-accepts what the engine may use. It opens in a new tab.">
    <Btn label="Open admin web" onClick={() => window.open("/admin#token=" + sessionStorage.getItem("csbc-token"), "_blank", "noopener")} />
  </Card>
)

export function Raw() {
  const [out, run] = useRun(), [id, setId] = useState("")
  return (
    <Card title="Raw task JSON" text="Paste a task id to see the task and its graph as JSON.">
      <Row><input className={inp} value={id} onChange={(e) => setId(e.target.value)} placeholder="task id" autoComplete="off" /><Btn label="Show" onClick={() => run(() => api("/api/tasks/" + encodeURIComponent(id.trim())))} /></Row><Out out={out} />
    </Card>
  )
}

export function ResetAll({ after }: { after: () => void }) {
  const [out, run] = useRun(), [c, setC] = useState("")
  return (
    <Card title="Reset runtime data" text="Deletes every task, node, edge, asset, anchor, evidence row and event in this engine's data directory. It cannot be undone. Type RESET to enable the button.">
      <Row><input className={inp} value={c} onChange={(e) => setC(e.target.value)} placeholder="RESET" autoComplete="off" />
        <Btn label="Reset now" disabled={c !== "RESET"} onClick={async () => { await run(() => call("POST", "/api/dev/reset", { confirm: c })); setC(""); after() }} /></Row><Out out={out} />
    </Card>
  )
}

export const Reload = () => <Card title="Reload page" text="Re-reads the dashboard snapshot and this script from disk."><Btn label="Reload" onClick={() => location.reload()} /></Card>
