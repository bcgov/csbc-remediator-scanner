import { animate } from "motion/react"
import { useEffect, useRef } from "react"

export function CountUp({ value }: { value: number }) {
  const ref = useRef<HTMLSpanElement>(null)
  const prev = useRef(0)
  useEffect(() => {
    const c = animate(prev.current, value, { duration: 0.9, onUpdate: (v) => { if (ref.current) ref.current.textContent = String(Math.round(v)) } })
    prev.current = value
    return () => c.stop()
  }, [value])
  return <span ref={ref}>0</span>
}
