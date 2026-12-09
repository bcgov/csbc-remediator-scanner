import { useState, type ReactNode } from "react"

const NAME_KEY = "csbc-admin-name"
const NAME_PATTERN = /^[A-Za-z0-9 @_.-]{1,64}$/
const NEED = "Enter your name (1 to 64 letters, digits, space, @ _ . -) and tick the box first."
const flashes = new Map<string, string>()
const load = () => { try { return localStorage.getItem(NAME_KEY) || "" } catch { return "" } }
const takeFlash = (key: string) => { const t = flashes.get(key) || ""; flashes.delete(key); return { text: t, error: false } }

export const inputCls = "min-w-56 rounded border border-border bg-background px-2 py-1"
export const Field = ({ label, children }: { label: string; children: ReactNode }) => (
  <label className="flex flex-wrap items-center gap-x-3 gap-y-1"><span className="min-w-32 font-bold">{label}</span>{children}</label>
)

// Name + confirmation box + status shared by every write form; actions stay disabled until the sign-off is valid.
export function useSignoff(key: string, ackText: string, onDone: () => Promise<void>) {
  const [name, setName] = useState(load)
  const [ok, setOk] = useState(false)
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState(() => takeFlash(key))
  const ready = NAME_PATTERN.test(name) && ok
  async function run(action: (name: string) => Promise<unknown>) {
    if (!ready) return setMsg({ text: NEED, error: true })
    setBusy(true); setMsg({ text: "", error: false })
    try {
      await action(name)
      try { localStorage.setItem(NAME_KEY, name) } catch { /* storage unavailable */ }
      flashes.set(key, "Saved.")
      await onDone()
    } catch (e) { setMsg({ text: (e as Error).message, error: true }) } finally { setBusy(false) }
  }
  const fields = (
    <>
      <Field label="Your name"><input className={inputCls} type="text" maxLength={64} autoComplete="off" value={name} onChange={(e) => setName(e.target.value)} /></Field>
      <label className="flex items-center gap-2"><input type="checkbox" checked={ok} onChange={(e) => setOk(e.target.checked)} /><span>{ackText}</span></label>
    </>
  )
  const status = <p role="status" className={"min-h-5 " + (msg.error ? "font-bold text-red-500" : "")}>{msg.text}</p>
  return { fields, status, run, disabled: busy || !ready }
}
export type Signoff = ReturnType<typeof useSignoff>

export const Act = ({ s, text, action }: { s: Signoff; text: string; action: (name: string) => Promise<unknown> }) => (
  <button type="button" disabled={s.disabled} onClick={() => s.run(action)}
    className="rounded border border-border bg-card px-3 py-1 hover:border-gold disabled:cursor-not-allowed disabled:opacity-50">{text}</button>
)
