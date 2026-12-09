"""One Engine tick: plan, gate on a human approval, claim, run, write back."""

import logging

from tools.engine import Engine as ExecutionKernel, ExecutionBlocked
from tools.run_record import RunRecord

from . import app_findings, capabilities, dev_subject, layer_reads, planner_event, portfolio_subject, recipe_strike, referee, seen_routes, signal_finish, telemetry
from .contracts import RuntimeFault, decode_json, safe_error

LOG = logging.getLogger("csbc.runtime")


class EngineTick:
    def tick(self, task):
        task_id = task["id"]
        try:
            if self.store.settle_control(task_id):
                return
            pending = self.store.pending(task_id)
            record = RunRecord(self.store.root / "runs" / task["run_id"])
            if pending is None:
                self.store.begin_round(task_id)
                task = self.store.task(task_id)
                if task["used_rounds"] == 1:  # once per task: the layer doors for Knowledge and the stage
                    self.store.record_layer_reads(task_id, layer_reads.consult_dev(task["stage"], self.lab_auto))
                task = app_findings.attach(self.store, task, task["used_rounds"] == 1)
                planner = self.planners[task["planner"]]
                kernel = ExecutionKernel(record, before_hooks=(lambda _: self.store.task(task_id)["status"] == "running" and not self.stop.is_set(),))
                try:
                    decision = kernel.execute(self._call(task), lambda: planner_event.run(
                        self.store, task_id, task["planner"], planner, lambda: planner.decide(
                            {"task": task, "graph": self.store.graph(task_id),
                             "targets": self.store.plan_targets(task_id)})))
                except RuntimeFault as error:  # oversize prompt: referee stops; malformed decision: a strike, not a block
                    if error.code not in ("context_too_large", "invalid_agent_decision"):
                        raise
                    action, _ = referee.rule(self.store, task_id, safe_error(error), recoverable=error.code == "invalid_agent_decision")
                    return signal_finish.finish(self.store, task_id) if action == referee.STOP else self.store.next_tick(task_id)
                if self.store.settle_control(task_id):
                    return
                if decision.action == "finish":
                    return signal_finish.finish(self.store, task_id)
                try:
                    self.store.enqueue(task_id, decision.tool, decision.payload)
                except RuntimeFault as error:
                    if error.code != "invalid_agent_decision":
                        raise
                    # The referee rules (reorient/re-plan, or stop after enough strikes) instead of a hard block; the reason is recorded.
                    action, _ = referee.rule(self.store, task_id, safe_error(error))
                    return signal_finish.finish(self.store, task_id) if action == referee.STOP else self.store.next_tick(task_id)
                pending = self.store.pending(task_id)
            task = dict(task, verify_subject=(portfolio_subject.subject_for(task.get("app"))
                                            or dev_subject.current(self.store.root)),
                        seen_routes=seen_routes.from_graph(self.store.graph(task_id)) | seen_routes.approved(task.get("app")))
            try:  # gate before any claim: no lease or heartbeat is held while a human decides
                scope = capabilities.approval_scope(pending["tool"], task, decode_json(pending["payload"]))
            except RuntimeFault as error:
                return recipe_strike.refuse(self.store, self.lab_auto, task_id, pending, error)  # DEV: a strike
            if self.store.gate_intent(task_id, pending, scope) == "waiting":
                if self.lab_auto is not None and self.lab_auto.decide(self.store, task_id, pending, scope):
                    self.notify()  # DEV only: lab or standing-accept approval decided at creation
                return
            claim = self.store.claim_intent(task_id, pending["id"])
            started, approval = False, None
            if scope is not None:
                try:
                    approval = self.store.consume_approval(task_id, pending["id"])
                except RuntimeFault:
                    self._unclaim(task_id, pending["id"], claim)
                    raise

            def execute():
                nonlocal started
                if not self.store.permits(task_id, pending["id"], claim) or self.stop.is_set():
                    raise RuntimeFault("A control request stopped dispatch.", "control_requested")
                self.store.heartbeat(task_id, pending["id"], claim)
                started, run_task = True, task if approval is None else dict(task, approval=approval)
                run_task["others_running"] = self.store.db.execute("SELECT COUNT(*) FROM tasks WHERE status IN ('running','pausing','cancelling') AND id<>?", (task_id,)).fetchone()[0]
                return capabilities.get(pending["tool"]).execute(run_task)

            kernel = ExecutionKernel(record, before_hooks=(
                lambda _: self.store.permits(task_id, pending["id"], claim) and not self.stop.is_set(),
            ))
            try:
                with self._beating(task_id, pending["id"], claim):
                    result = kernel.execute(self._call(task), execute)
            except (ExecutionBlocked, RuntimeFault):
                if not started:
                    self._unclaim(task_id, pending["id"], claim)
                raise
            telemetry.writeback(self.store, task_id, pending["id"], claim, pending["tool"], result)
            if not self.store.settle_control(task_id):
                self.store.next_tick(task_id)
        except (RuntimeFault, ExecutionBlocked) as error:
            if not self.store.settle_control(task_id):
                self.store.fail(task_id, safe_error(error))
        except Exception as error:
            LOG.exception("Task %s failed; request and model payloads omitted", task_id)
            self.store.fail(task_id, safe_error(error), status="failed")
