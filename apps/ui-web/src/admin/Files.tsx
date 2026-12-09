import { post } from "@/lib/api"
import { Act, useSignoff } from "./Signoff"
import type { Layer } from "./Health"
import { Dot, Note, Table, orDash, type Colour } from "./Ui"

const STATE: Record<string, Colour> = { accepted: "healthy", changed: "degraded", not_accepted: "not_connected", not_covered: "unknown", missing: "degraded" }
const WRITABLE = ["identity", "workflow", "knowledge", "capabilities", "governance"]
const HEADS = ["Path", "What it is", "State", "Accepted by", "Accepted on"]
const ACK = "I accept the current version of these files. It is recorded in the admin audit log."
const accept = (layer: string, name: string, path?: string) => post("/api/admin/accept", { name, confirm: true, layer, ...(path && { path }) })

export function Files({ layer, onDone }: { layer: Layer; onDone: () => Promise<void> }) {
  const id = String(layer.id).toLowerCase()
  const writable = WRITABLE.includes(id)
  const s = useSignoff(id, ACK, onDone)
  const rows = layer.files.map((f) => [
    <code>{f.path}</code>, f.note || "", <Dot colour={STATE[f.state] || "unknown"} label={f.state} />, orDash(f.accepted_by), orDash(f.accepted_at),
    ...(writable ? [f.state === "missing" ? "" : <Act s={s} text={["not_accepted", "changed"].includes(f.state) ? "Accept" : "Re-accept"} action={(n) => accept(id, n, f.path)} />] : []),
  ])
  return (
    <div>
      <h3 className="font-bold">Files in this layer</h3>
      {writable && (
        <div className="my-2 flex flex-col items-start gap-2 rounded border border-border bg-muted/40 p-3">
          {s.fields}<Act s={s} text="Accept current versions of this layer" action={(n) => accept(id, n)} />{s.status}
        </div>
      )}
      {rows.length ? <Table heads={writable ? [...HEADS, "Action"] : HEADS} rows={rows} /> : <Note>No files listed for this layer.</Note>}
      {!writable && <Note>This layer is read-only here: it is not covered by the layer acceptance door.</Note>}
    </div>
  )
}
