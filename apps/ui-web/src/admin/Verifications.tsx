import { motion } from "motion/react"
import type { ReactNode } from "react"
import { post } from "@/lib/api"
import { Act, useSignoff } from "./Signoff"
import { Note, Table, humanize, orDash } from "./Ui"

const ACK = "I approve exactly this request, once. It is recorded in the audit log."
const rule = (v: unknown) => JSON.stringify(v)
const Section = ({ title, children }: { title: string; children: ReactNode }) => <div><h4 className="font-bold">{title}</h4>{children}</div>

function Details({ scope }: { scope: any }) {
  const recipe = scope.recipe || {}
  if (!Array.isArray(recipe.refutations)) return <Note>Older verification format: decide it in the 99 DEV tab.</Note>
  const control = recipe.control || {}, limits = scope.limits || {}, hyp = recipe.hypothesis || {}
  const required: string[] = recipe.required || []
  const rows = recipe.refutations.map((r: any) => [orDash(r.id) + (required.includes(r.id) ? " (required)" : ""), humanize(orDash(r.kind)), orDash(r.method), orDash(r.path), orDash(r.follow), rule(r.valid_if), rule(r.refutes_if)])
  return (
    <>
      <Section title="What the agent wants to prove"><Note>{orDash(hyp.claim) + " Predicts: " + orDash(rule(hyp.prediction))}</Note></Section>
      <Section title="The page it checks first"><Note>{"Candidates: " + (Array.isArray(control.candidates) ? control.candidates.join(", ") : orDash(control.candidates)) + ". Must answer with: " + orDash(rule(control.accept))}</Note></Section>
      <Section title="Then it tries to disprove it with"><Table heads={["Id", "Kind", "Method", "Path", "Follow redirects", "Claim holds if", "Claim is refuted if"]} rows={rows} /></Section>
      <Note>{"Limits: at most " + orDash(limits.max_requests) + " requests in " + orDash(limits.max_seconds) + " seconds."}</Note>
    </>
  )
}

function Card({ item, onDone, idx }: { item: any; idx: number; onDone: () => Promise<void> }) {
  const s = useSignoff("verify-" + item.id.slice(0, 8), ACK, onDone)
  const send = (decision: string) => (name: string) => post("/api/admin/decisions", { approval_id: item.id, scope_sha256: item.scope_sha256, decision, name, confirm: true })
  const can = Array.isArray(item.scope?.recipe?.refutations)
  return (
    <motion.div layout initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: Math.min(idx, 8) * 0.07 }} whileHover={{ y: -2 }} className="glass glass-hover my-3 flex flex-col items-start gap-2 rounded-xl border p-4">
      <h3 className="font-bold">{"Task " + String(item.task_id).slice(0, 8)}</h3>
      <Details scope={item.scope || {}} />
      {can && <>{s.fields}<div className="flex gap-2"><Act s={s} text="Approve this request" action={send("approve")} /><Act s={s} text="Deny" action={send("deny")} /></div></>}
      {s.status}
    </motion.div>
  )
}

export const Verifications = ({ items, onDone }: { items: any[]; onDone: () => Promise<void> }) => (
  <div>
    <Note>Scans wait for a pre-approval, in the Governance tab.</Note>
    {items.length ? items.map((a, i) => <Card key={a.id} idx={i} item={a} onDone={onDone} />) : <Note>Nothing is waiting for your approval.</Note>}
  </div>
)
