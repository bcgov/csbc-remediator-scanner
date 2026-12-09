const val = (v: unknown) => (v === undefined || v === null || v === "" ? "not recorded" : String(v))
const yn = (v: unknown) => (v === undefined ? "" : v ? "yes" : "no")
const ms = (v: unknown) => (v === undefined ? "" : v + " ms")
const checked = (d: any) => (d.checked_at || "") + (d.checked_by ? " by " + d.checked_by : "")

export type Kind = { id: string; agent: string; api: string; title: string; intro: string; what: string; note: string; rows: (d: any) => [string, unknown][] }

export const KINDS: Kind[] = [
  { id: "copilot-check", agent: "copilot", api: "/api/dev/copilot-check", title: "Hosted Copilot CLI", what: "Copilot call",
    intro: "Runs the interactive agent through the installed Copilot CLI. Tool use remains subject to workflow and governance gates.",
    note: "The button makes one real Copilot call and uses quota. Connected means exit code 0 and the random nonce echoed back.",
    rows: (d) => [["Version", d.version], ["Binary", d.binary], ["GitHub login", d.github_login || "not exposed (" + val(d.github_login_source) + ")"],
      ["Model", d.model], ["Latency", ms(d.latency_ms)], ["Nonce echoed", yn(d.nonce_echoed)], ["Checked", checked(d)]] },
  { id: "local-model-check", agent: "local", api: "/api/dev/local-model-check", title: "Local models (Spark GPU)", what: "local model call",
    intro: "Local models on the Spark GPU server. The scanner agent uses them to plan and run scans. Not a chat.",
    note: "The button makes one real call to the selected model. Connected means HTTP 200 and the random nonce echoed back.",
    rows: (d) => [["Endpoint", d.endpoint], ["Tunnel up", yn(d.tunnel_up)], ["Model", d.model], ["HTTP status", d.http_status],
      ["Latency", ms(d.latency_ms)], ["Nonce echoed", yn(d.nonce_echoed)], ["Error", d.error], ["Checked", checked(d)]] },
]

export const LABELS: Record<string, [string, string]> = {
  connected: ["ok", "Connected"], not_authenticated: ["bad", "Not authenticated"], not_installed: ["bad", "Not installed"],
  tunnel_down: ["bad", "Tunnel down"], no_model_loaded: ["bad", "No model loaded"], error: ["bad", "Error"], never_tested: ["neutral", "Never tested"],
}
export const val_ = val
