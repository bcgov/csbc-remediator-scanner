import { useCallback, useState } from "react"
import { call } from "@/lib/api"
import { Btn, Card, Note, Out, Row, inp, usePoll, useRun } from "./Kit"

const who = (v: string, set: (s: string) => void) => <input className={inp} value={v} onChange={(e) => set(e.target.value)} placeholder="your name" autoComplete="off" />
const link = (t: string, h: string) => <a className="text-sm text-primary underline" href={h} target="_blank" rel="noopener noreferrer">{t}</a>

export function Tunnel() {
  const [out, run] = useRun(), [name, setName] = useState(""), [tok, setTok] = useState("")
  const { v, err, reload } = usePoll(useCallback(() => call("GET", "/api/dev/tunnel"), []))
  const act = (body: object) => async () => { await run(() => call("POST", "/api/dev/tunnel", { ...body, name, confirm: true })); setTimeout(reload, 3000) }
  const login = async () => { const token = tok; setTok(""); await act({ action: "login", token })() }
  return (
    <Card title="Tunnel" text="Starts or stops the local OpenShift tunnel. The click is audited under your name.">
      <Row><strong>{err ? "Tunnel status unavailable: " + err : v ? v.status : "OC ?"}</strong>{who(name, setName)}
        <Btn label="Activate tunnel" onClick={act({ action: "start" })} /><Btn label="Stop tunnel" onClick={act({ action: "stop" })} /><Btn label="Refresh" onClick={reload} /></Row>
      <Note>{v?.login_expired ? "Login expired: run oc login in WSL" : ""}</Note>
      <Row>{link("Get new token", "https://oauth-openshift.apps.cluster.example.com/oauth/token/request")}{link("OpenShift console", "https://console.apps.cluster.example.com/add/all-namespaces")}</Row>
      <Row><input className={inp} type="password" value={tok} onChange={(e) => setTok(e.target.value)} placeholder="Paste your OpenShift token" autoComplete="off" /><Btn label="Log in" onClick={login} /></Row><Out out={out} />
    </Card>
  )
}

export function Spark() {
  const [out, run] = useRun(), [name, setName] = useState("")
  const { v, err, reload } = usePoll(useCallback(() => call("GET", "/api/dev/spark-tunnel"), []))
  const act = (action: string) => async () => { await run(() => call("POST", "/api/dev/spark-tunnel", { action, name, confirm: true })); reload() }
  const mark = err ? "? Spark status unavailable: " + err : !v ? "? Checking..." : v.up ? "✔ Spark connected" : "✖ Spark not connected"
  return (
    <Card title="Spark" text="Connects the scanner to the AI models on the Spark. The click is audited under your name.">
      <Row><strong style={{ color: v ? (v.up ? "var(--success)" : "var(--danger)") : "" }}>{mark}</strong>{who(name, setName)}
        <Btn label="Start" onClick={act("start")} /><Btn label="Stop" onClick={act("stop")} /><Btn label="Refresh" onClick={reload} /></Row>
      <Note>{v?.up ? "Model in use: " + (v.model || "not answering yet") : ""}</Note><Out out={out} />
    </Card>
  )
}
