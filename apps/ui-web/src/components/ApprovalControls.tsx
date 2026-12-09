import { useState } from "react"
import { post } from "@/lib/api"

const OK = /^[A-Za-z0-9@_. -]{1,64}$/
const btn = "rounded border border-border px-3 py-1 text-sm transition-transform active:scale-95 disabled:opacity-50"
const saved = () => { try { return sessionStorage.getItem("csbc-approver") || "" } catch { return "" } }

export function ApprovalControls({ id }: { id: string }) {
  const [who, setWho] = useState(saved), [msg, setMsg] = useState(""), [busy, setBusy] = useState(false)
  const off = busy || !OK.test(who.trim())
  const decide = async (decision: "approve" | "deny") => {
    setBusy(true)
    try {
      await post("/api/approvals/" + encodeURIComponent(id), { decision, approver: who.trim() })
      try { sessionStorage.setItem("csbc-approver", who.trim()) } catch { /* optional */ }
      setMsg(decision === "approve" ? "Approved. The scan will start." : "Denied. The task is blocked.")
    } catch (e) { setMsg("Not recorded: " + (e as Error).message) }
    setBusy(false)
  }
  return (
    <div className="mt-2 space-y-2">
      <div className="flex flex-wrap gap-2">
        <input value={who} onChange={(e) => setWho(e.target.value)} maxLength={64} autoComplete="off" placeholder="Your name" aria-label="Approver name"
          className="min-w-64 rounded border border-border bg-field px-2 py-1 text-sm" />
        <button disabled={off} onClick={() => decide("approve")} className={btn}>Approve this scope</button>
        <button disabled={off} onClick={() => decide("deny")} className={btn}>Deny</button>
      </div>
      {msg && <p className="text-xs text-muted-foreground">{msg}</p>}
    </div>
  )
}
