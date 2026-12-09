import { useState } from "react"
import { post } from "@/lib/api"
import { Act, Field, inputCls, useSignoff } from "./Signoff"
import { Dot, Note, Table, orDash, type Colour } from "./Ui"

const STATUS: Record<string, Colour> = { active: "healthy", expired: "degraded", revoked: "not_connected", invalid: "unknown" }
const HEADS = ["Id", "Tool", "Approver", "Issued", "Valid days", "Expires", "Status", "Action"]
const ACK = "I approve this exact tool and scope. It stays in the admin audit log and the governance change log must record it."
const NO_APPS = "No scannable application is available."
const TOOLS = ["scan_nmap", "scan_zap", "custom_path"]

export function Preapprovals({ data, apps, onDone }: { data: any; apps: any[]; onDone: () => Promise<void> }) {
  const s = useSignoff("preapprovals", ACK, onDone)
  const scannable = apps.filter((a) => a.scannable)
  const [tool, setTool] = useState(TOOLS[0])
  const [app, setApp] = useState("")
  const [days, setDays] = useState(7)
  const create = async (name: string) => {
    if (!scannable.length) throw new Error(NO_APPS)
    return post("/api/admin/preapprovals", { action: "create", name, confirm: true, tool, app_id: app || scannable[0].id, valid_days: days })
  }
  const rows = data.entries.map((e: any) => [
    e.id, e.tool, e.approver, orDash(e.issued_at), orDash(e.valid_days), orDash(e.expires_at), <Dot colour={STATUS[e.status] || "unknown"} label={e.status} />,
    e.status === "active" ? <Act s={s} text="Revoke" action={(name) => post("/api/admin/preapprovals", { action: "revoke", name, confirm: true, id: e.id })} /> : "",
  ])
  return (
    <div>
      <h3 className="font-bold">Pre-approvals</h3>
      {!data.file_present ? <Note>No pre-approvals file yet (not set up)</Note> : rows.length ? <Table heads={HEADS} rows={rows} /> : <Note>The pre-approvals file has no entries.</Note>}
      <div className="my-2 flex flex-col items-start gap-2 rounded border border-border bg-muted/40 p-3">
        <h4 className="font-bold">New pre-approval</h4>
        <Field label="Tool"><select className={inputCls} value={tool} onChange={(e) => setTool(e.target.value)}>{TOOLS.map((t) => <option key={t}>{t}</option>)}</select></Field>
        <Field label="Application"><select className={inputCls} value={app} onChange={(e) => setApp(e.target.value)}>{scannable.map((a) => <option key={a.id} value={a.id}>{a.name || a.id}</option>)}</select></Field>
        <div className="flex flex-wrap items-center gap-3"><span className="min-w-32 font-bold">Valid for</span>
          {[7, 14].map((d) => <label key={d} className="flex items-center gap-2"><input type="radio" name="valid_days" checked={days === d} onChange={() => setDays(d)} />{d} days</label>)}
        </div>
        {s.fields}<Act s={s} text="Create pre-approval" action={create} />{s.status}
        {!scannable.length && <Note>{NO_APPS}</Note>}
      </div>
    </div>
  )
}
