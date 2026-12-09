import { useEffect, useState } from "react"
import { call } from "@/lib/api"
import { Btn, Card, Out, Row, Switch, inp, useRun } from "./Kit"

export function Info({ out, reload }: { out: string | null; reload: () => void }) {
  return <Card title="Server info" text="Where the engine keeps its data and how much it holds."><Btn label="Refresh info" onClick={reload} /><Out out={out} /></Card>
}

export function Seed({ fixtures, after }: { fixtures: string[]; after: () => void }) {
  const [out, run] = useRun(), [fx, setFx] = useState(""), [n, setN] = useState("1")
  return (
    <Card title="Seed demo tasks" text="Runs the transparent demo planner on a fixture. Local only; nothing leaves the machine.">
      <Row>
        <select className={inp} value={fx || fixtures[0]} onChange={(e) => setFx(e.target.value)}>{fixtures.map((f) => <option key={f}>{f}</option>)}</select>
        <select className={inp} value={n} onChange={(e) => setN(e.target.value)}>{[1, 2, 3].map((k) => <option key={k} value={k}>{k + " task(s)"}</option>)}</select>
        <Btn label="Seed" onClick={async () => { await run(() => call("POST", "/api/dev/seed", { fixture: fx || fixtures[0], count: Number(n) })); after() }} />
      </Row><Out out={out} />
    </Card>
  )
}

export function Connection() {
  const [out, run] = useRun()
  return <Card title="Check connection" text="Read-only status of the local pieces. It restarts nothing and opens no network call."><Btn label="Check" onClick={() => run(() => call("GET", "/api/dev/connection"))} /><Out out={out} /></Card>
}

export function Subject() {
  const [out, run] = useRun(), [on, setOn] = useState(false)
  const read = () => run(async () => { const s = await call("GET", "/api/dev/subject"); setOn(s.enabled === true); return s })
  useEffect(() => { read() }, [])
  const change = async (v: boolean) => { setOn(v); await run(() => call("POST", "/api/dev/subject", { enabled: v })); read() }
  return (
    <Card title="Verification subject" text="The repository and issue come from CSBC_REPOSITORY and CSBC_ISSUE in the engine's environment. This switch starts OFF; while it is off, or a value is missing, no verification is prepared. It approves nothing: the human approval stays separate.">
      <Row><Switch id="dev-subject-switch" on={on} onChange={change} /><label htmlFor="dev-subject-switch" className="text-sm">Allow verification with this subject</label></Row><Out out={out} />
    </Card>
  )
}
