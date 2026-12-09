import { useState } from "react"
import { post } from "@/lib/api"
import { Btn, Note, Row, inp } from "./Kit"

const OK = /^[A-Za-z0-9@_. -]{1,64}$/
const saved = () => { try { return sessionStorage.getItem("csbc-approver") || "" } catch { return "" } }

export function Approve({ id, done }: { id: string; done: () => void }) {
  const [who, setWho] = useState(saved), [msg, setMsg] = useState("")
  const off = !OK.test(who.trim())
  const decide = (decision: string) => async () => {
    try {
      await post("/api/approvals/" + encodeURIComponent(id), { decision, approver: who.trim() })
      try { sessionStorage.setItem("csbc-approver", who.trim()) } catch { /* optional */ }
      setMsg(decision === "approve" ? "Approved. The scan will start." : "Denied. The task is blocked.")
    } catch (e) { setMsg("Not recorded: " + (e as Error).message) }
    done()
  }
  return (
    <div><Row><input className={inp + " min-w-64"} value={who} onChange={(e) => setWho(e.target.value)} maxLength={64} autoComplete="off" placeholder="Your name" aria-label="Approver name" />
      <Btn label="Approve this scope" disabled={off} onClick={decide("approve")} /><Btn label="Deny" disabled={off} onClick={decide("deny")} /></Row><Note>{msg}</Note></div>
  )
}
