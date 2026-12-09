import { call } from "@/lib/api"
import { Btn, Note, Out, Row, useRun } from "./Kit"

type Info = Record<string, any> | null

export function LabAuto({ info, reload }: { info: Info; reload: () => void }) {
  const [out, run] = useRun(), on = info ? info.lab_auto === true : null
  return (
    <>
      <Note>Lab auto-approval (DEV): approves verify_candidate for csbc-lab-synthetic when it is created. Off until you turn it on; resets to off when the engine restarts.</Note>
      <Row><Btn label={on ? "Turn lab auto-approval OFF" : "Turn lab auto-approval ON"} disabled={on === null} onClick={async () => { await run(() => call("POST", "/api/dev/lab-auto", { enabled: !on })); reload() }} /></Row><Out out={out} />
    </>
  )
}

export function Standing({ info, reload }: { info: Info; reload: () => void }) {
  const [out, run] = useRun(), on = info ? info.standing_accept === true : null
  return (
    <>
      <Note>Standing accept (DEV only): approves every scan and verification for DEV-scannable apps (also OpenShift passive scans in DEV) and accepts changed layers in memory. Off until you turn it on; resets to off when the engine restarts. Only works with the default DEV data directory.</Note>
      <Row><Btn label={on ? "Turn standing accept OFF" : "Turn standing accept ON"} disabled={on === null || info?.standing_accept_allowed !== true} onClick={async () => { await run(() => call("POST", "/api/dev/standing-accept", { enabled: !on })); reload() }} /></Row><Out out={out} />
    </>
  )
}
