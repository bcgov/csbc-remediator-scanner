import { useCallback } from "react"
import { api } from "@/lib/api"
import { Banner, Btn, Card, Note, usePoll } from "./Kit"
import { Approve } from "./Approve"
import { ResetApp, Settings } from "./Settings"
import { LabAuto, Standing } from "./Toggles"

export function Manual({ info, reload }: { info: Record<string, any> | null; reload: () => void }) {
  const { v, reload: again } = usePoll(useCallback(() => api<any[]>("/api/approvals?status=pending"), []))
  return (
    <Card title="Manual approvals (testing only)" text="Approve or deny a waiting scan by hand while the Admin pre-approval flow is not built. Not for normal use.">
      <Banner show={info?.lab_auto === true}>LAB AUTO-APPROVAL ACTIVE: verifications for csbc-lab-synthetic are approved automatically as dev-lab-auto. Nothing else is.</Banner>
      <Btn label="Refresh" onClick={again} />
      {v && !v.length && <Note>Nothing is waiting.</Note>}
      {v?.map((i) => <div key={i.id}><strong>{i.tool + " (task " + String(i.task_id).slice(0, 8) + ")"}</strong><Approve id={i.id} done={again} /></div>)}
      <LabAuto info={info} reload={reload} />
      <Settings info={info} reload={reload} />
      <Card title="Task budgets (DEV)" text="Rounds, steps and wall-clock time per task. We (operators) set these. For now all are unlimited (0 = pending to limit) so the agent is not cut short mid-reasoning.">
        {["Planner rounds (max_rounds)", "Capability steps (max_steps)", "Wall-clock seconds (max_seconds)"].map((l) => <div key={l} className="flex flex-wrap gap-2"><strong>{l}</strong><Note>current: unlimited (0) · recorded for pattern analysis</Note></div>)}
      </Card>
      <ResetApp />
      <Standing info={info} reload={reload} />
    </Card>
  )
}
