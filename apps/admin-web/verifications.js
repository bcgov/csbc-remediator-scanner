import { post, ENDPOINTS } from "./api.js";
import { el, note, table, humanize, orDash } from "./dom.js";
import { signoff } from "./form.js";

const VERIFY_TOOL = "verify_candidate";
const ACK = "I approve exactly this request, once. It is recorded in the audit log.";
const OLD_FORMAT = "Older verification format: decide it in the 99 DEV tab.";

// Rules come from the agent: shown as plain text only, never parsed as markup.
const rule = (value) => JSON.stringify(value);
const section = (title, body) => el("div", {}, [el("h4", { text: title }), body]);

function refutationRows(recipe) {
  const required = recipe.required || [];
  return recipe.refutations.map((r) => [
    orDash(r.id) + (required.includes(r.id) ? " (required)" : ""), humanize(orDash(r.kind)), orDash(r.method),
    orDash(r.path), orDash(r.follow), rule(r.valid_if), rule(r.refutes_if)]);
}

function details(scope) {
  const recipe = scope.recipe || {};
  if (!Array.isArray(recipe.refutations)) return [note(OLD_FORMAT)];
  const control = recipe.control || {};
  const limits = scope.limits || {};
  return [
    section("What the agent wants to prove",
      note(orDash((recipe.hypothesis || {}).claim) + " Predicts: " + orDash(rule((recipe.hypothesis || {}).prediction)))),
    section("The page it checks first",
      note("Candidates: " + (Array.isArray(control.candidates) ? control.candidates.join(", ") : orDash(control.candidates)) +
        ". Must answer with: " + orDash(rule(control.accept)))),
    section("Then it tries to disprove it with", table(
      ["Id", "Kind", "Method", "Path", "Follow redirects", "Claim holds if", "Claim is refuted if"],
      refutationRows(recipe))),
    note("Limits: at most " + orDash(limits.max_requests) + " requests in " + orDash(limits.max_seconds) + " seconds."),
  ];
}

function card(item, onDone) {
  const sign = signoff({ key: "verify-" + item.id.slice(0, 8), ackText: ACK, onDone });
  const send = (decision) => (name) => post(ENDPOINTS.DECISIONS, {
    approval_id: item.id, scope_sha256: item.scope_sha256, decision, name, confirm: true });
  const buttons = (item.scope || {}).recipe && Array.isArray(item.scope.recipe.refutations) ? [
    sign.bind(el("button", { text: "Approve this request", attrs: { type: "button" } }), send("approve")),
    sign.bind(el("button", { text: "Deny", attrs: { type: "button" } }), send("deny"))] : [];
  return el("div", { className: "card" }, [
    el("h3", { text: "Task " + String(item.task_id).slice(0, 8) }), ...details(item.scope || {}),
    ...(buttons.length ? [...sign.fields, ...buttons] : []), sign.status]);
}

export function renderVerifications(approvals, onDone) {
  const pending = approvals.filter((a) => a.tool === VERIFY_TOOL);
  return el("div", {}, [
    note("Scans wait for a pre-approval, in the Governance tab."),
    ...(pending.length ? pending.map((a) => {
      try { return card(a, onDone); } catch (e) {
        return el("div", { className: "card" }, [note("This request cannot be displayed. Check it in the 99 DEV tab.")]);
      }
    }) : [note("Nothing is waiting for your approval.")]),
  ]);
}
