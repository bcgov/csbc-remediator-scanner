import { AnimatePresence, motion } from "motion/react"
import { useState, type ReactNode } from "react"

const BADGE: Record<string, string> = { ok: "border-green-500/60 text-green-500", warn: "border-yellow-500/60 text-yellow-500", bad: "border-red-500/60 text-red-500", gap: "border-purple-500/60 text-purple-400", neutral: "border-border text-muted-foreground" }

function Disc({ summary, children }: { summary: string; children: ReactNode }) {
  const [open, setOpen] = useState(false)
  return (
    <div>
      <button type="button" aria-expanded={open} onClick={() => setOpen(!open)} className="cursor-pointer text-sm underline">{summary}</button>
      <AnimatePresence initial={false}>
        {open && <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden"><div className="space-y-1 pt-2 text-sm">{children}</div></motion.div>}
      </AnimatePresence>
    </div>
  )
}

// Renders only the tags the generated dashboard uses; anything else keeps just its children.
export function DomNode({ n }: { n: Node }): ReactNode {
  if (n.nodeType === 3) return n.textContent
  if (!(n instanceof Element)) return null
  const kids = [...n.childNodes].map((c, i) => <DomNode key={i} n={c} />)
  const tag = n.tagName.toLowerCase(), cls = n.classList
  if (tag === "details") {
    const sum = n.querySelector("summary")
    return <Disc summary={sum?.textContent ?? ""}>{[...n.childNodes].filter((c) => c !== sum).map((c, i) => <DomNode key={i} n={c} />)}</Disc>
  }
  if (tag === "a") return <a className="underline" href={(n.getAttribute("href") ?? "").replace(/^\.\.\//, "/")}>{kids}</a>
  if (cls.contains("badge")) return <span className={"inline-block rounded-full border px-2 text-xs font-semibold " + (BADGE[[...cls].find((c) => BADGE[c]) ?? "neutral"])}>{kids}</span>
  if (cls.contains("source")) return <span className="block text-xs text-muted-foreground">{kids}</span>
  if (tag === "p") return <p className={cls.contains("mono") ? "font-mono text-xs break-all" : ""}>{kids}</p>
  return <span className={cls.contains("mono") ? "font-mono" : ""}>{kids}</span>
}
