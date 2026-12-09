import { motion } from "motion/react"
import { type ReactNode, useCallback, useEffect, useState } from "react"

export const inp = "rounded border border-border bg-field px-2 py-1 text-sm"
const btn = "rounded border border-border px-3 py-1 text-sm transition-transform hover:bg-accent active:scale-95 disabled:opacity-50"

export const Card = ({ title, text, children }: { title: string; text?: string; children?: ReactNode }) => (
  <motion.section variants={{ hidden: { opacity: 0, y: 14 }, show: { opacity: 1, y: 0 } }} className="glass space-y-3 rounded-lg border border-border p-5">
    <h3 className="text-base font-bold">{title}</h3>
    {text && <p className="text-sm text-muted-foreground">{text}</p>}
    {children}
  </motion.section>
)

export const Row = ({ children }: { children: ReactNode }) => <div className="flex flex-wrap items-center gap-2">{children}</div>
export const Note = ({ children }: { children: ReactNode }) => <p className="text-sm text-muted-foreground">{children}</p>

export const Btn = ({ label, onClick, disabled }: { label: string; onClick: () => void; disabled?: boolean }) => (
  <button type="button" onClick={onClick} disabled={disabled} className={btn}>{label}</button>
)

export const Banner = ({ show, children }: { show: boolean; children: ReactNode }) => (
  <motion.p initial={false} animate={{ height: show ? "auto" : 0, opacity: show ? 1 : 0 }} className="overflow-hidden rounded bg-[#b00020] text-center font-bold text-white" aria-hidden={!show}>
    <span className="block p-2">{children}</span>
  </motion.p>
)

export const Switch = ({ on, onChange, id }: { on: boolean; onChange: (v: boolean) => void; id: string }) => (
  <button id={id} type="button" role="switch" aria-checked={on} onClick={() => onChange(!on)} className={"flex h-6 w-11 items-center rounded-full p-0.5 transition-colors " + (on ? "justify-end bg-primary" : "justify-start bg-muted")}>
    <motion.span layout transition={{ type: "spring", stiffness: 500, damping: 32 }} className="size-5 rounded-full bg-white" />
  </button>
)

export function useRun() {
  const [out, setOut] = useState<string | null>(null)
  const run = useCallback(async (action: () => Promise<unknown>) => {
    setOut("Working...")
    try { setOut(JSON.stringify(await action(), null, 2)) } catch (e) { setOut("Error: " + (e as Error).message) }
  }, [])
  return [out, run] as const
}

export const Out = ({ out }: { out: string | null }) => out === null ? null : <pre className="max-h-64 overflow-auto rounded bg-field p-2 text-xs">{out}</pre>

export function usePoll<T>(load: () => Promise<T>, every = 0) {
  const [v, setV] = useState<T | null>(null)
  const [err, setErr] = useState("")
  const reload = useCallback(() => load().then((d) => { setV(d); setErr("") }, (e) => { setV(null); setErr((e as Error).message) }), [load])
  useEffect(() => { reload(); if (!every) return; const t = setInterval(reload, every); return () => clearInterval(t) }, [reload, every])
  return { v, err, reload }
}
